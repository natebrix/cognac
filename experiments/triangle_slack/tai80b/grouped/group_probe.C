// Offline single-parent replay. Each line of stdin names a line restriction.
// Never mutates a search tree. DNN bounds use the parent's fixed cut pool.
#include "qap.h"
#include "assign.h"
#include "dnn.h"
#include "dnncut.h"
#include "state.h"
#include <algorithm>
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
static void check(bool ok, const char *why) {
    if (!ok) throw runtime_error(why);
}

struct Trial {
    QAP *q;
    int n, original;
    QAP reduced;
    vector<int> free_rows, free_cols;
    double cutoff;
    DNNPool pool;
    DNNWarm parent;

    // Read the shared parent, never the child-specific assignments.
    void load(const string &state) {
        ifstream f(state);
        string s;
        while (getline(f, s) && s.rfind("warm_starts ", 0) != 0) {}
        check(s=="warm_starts 1" && getline(f,s), "Expected one shared parent");
        istringstream line(s);
        int m, fixed, ext;
        string tag, cuts, token;
        original = q->A->m;
        check((line >> tag >> m) && tag == "warm" && m>0 && m<=original, "Bad warm start");
        // Fixes and cuts use original indices. Y, Z and the elimination
        // mask use the remaining rows and columns in increasing order.
        QAPAssignment a(original);
        for (int i=0; i<original; ++i) {
            check((line >> fixed) && fixed>=-1 && fixed<original, "Invalid fix");
            if (fixed<0) free_rows.push_back(i);
            else {
                check(a.pinv[fixed]==-1, "Repeated fix");
                a.fix(i,fixed);
            }
        }
        for (int j=0; j<original; ++j) if (a.pinv[j]==-1) free_cols.push_back(j);
        n=m;
        check(int(free_rows.size())==n && int(free_cols.size())==n, "Inconsistent fixes");
        if (n!=original) {
            reduceQAP(q,&reduced,a);
            q=&reduced;
        }
        double x;
        for (int i=0; i<n*n; ++i) line >> x;
        check((line >> ext >> cuts >> token) && token[0] == '@', "Expected an external token");
        check(dnn_pool_decode(cuts, pool) && pool.side == 0 && !pool.cuts.empty(), "Expected a row cut pool");
        string path=token.substr(1);
        check(!path.empty(), "No token path");
        if (path[0]!='/') path=state.substr(0,state.find_last_of('/')+1)+path;
        ifstream payload(path);
        check(bool(getline(payload, token)), "Missing DNN token");
        unique_ptr<DNNWarm> pw(static_cast<DNNWarm *>(dnn_state_decode(token)));
        const size_t dim = n*n+1;
        check(pw && pw->m == n && pw->Y.size()==dim*dim && pw->Z.size()==dim*dim, "Bad parent dimensions");
        parent=move(*pw);
    }

    void run(const string &tag, int j, int steps, int child_steps, const vector<int> &ids) {
        check(steps>=1 && child_steps>=0 && !ids.empty(), "Invalid probe");
        vector<unsigned char> mask(n*n);
        const bool row = tag.rfind("row-", 0)==0;
        check(!child_steps || (!row && n==original), "Handover probes require a root column");
        auto local=[](const vector<int> &v,int id) {
            auto it=find(v.begin(),v.end(),id);
            check(it!=v.end(), "Index fixed or outside problem");
            return int(it-v.begin());
        };
        int line=local(row ? free_rows : free_cols,j);
        auto cell=[&](int id) {
            int k=local(row ? free_cols : free_rows,id);
            return row ? line*n+k : k*n+line;
        };
        for (int k=0; k<n; ++k) mask[row ? line*n+k : k*n+line]=1;
        for (int i : ids) {
            check(mask[cell(i)], "Repeated member");
            mask[cell(i)]=0;
        }
        auto cols=free_cols;
        DNNParams par;
        par.gamma=par.gamma1=1;
        par.cheb_degree=3; par.tight_lam=2; par.refresh=120; par.beta=0.21;
        par.beta_sched="w=0.36,wc=2.88"; par.cross=2; par.cross_first=0;
        par.warm_primal=1; par.hopeless_after=0; par.max_iter=steps;
        par.lazycert=0; par.child_bounds=1; par.elim=mask.data();
        DNNCutParams pc;
        pc.side=0; pc.pool_in=&pool; pc.other_orig=&cols;
        DNNWarm grouped;
        int kept=0;
        const auto start=clock();
        auto r=dnn_pool_bound(q->A,q->B,q->C,q->shift,cutoff,par,free_rows,original,pc,&parent,
                              child_steps ? &grouped : nullptr,&kept);
        const double cost=double(clock()-start)/CLOCKS_PER_SEC;
        check(kept>0 && isfinite(r.lb) && isfinite(r.margin) && r.certificates && r.status!=DNN_ERROR, "Bad certificate");
        int closed=0;
        for (int i : ids) {
            double lb=r.lb;
            if (!r.child_lb.empty()) lb=max(lb,r.child_lb.at(cell(i)));
            closed+=lb>cutoff;
            cout<<"member "<<tag<<" "<<(row ? j : i)<<" "<<(row ? i : j)<<" "<<lb<<'\n';
        }
        cout<<"group "<<tag<<" "<<j<<" "<<ids.size()<<" "<<r.iterations<<" "<<r.lb<<" "<<closed
            <<" "<<kept<<" "<<cost<<endl;
        if (!child_steps || closed==(int)ids.size()) return;

        // A member has already satisfied the column restriction. There is
        // no mask on its smaller problem. Contract both starts identically.
        par.elim=nullptr; par.child_bounds=0; par.max_iter=child_steps;
        cols.erase(cols.begin()+j);
        for (int i : ids) {
            QAPAssignment a(n);
            a.fix(i,j);
            QAP sub;
            reduceQAP(q,&sub,a);
            auto subrows=free_rows;
            subrows.erase(subrows.begin()+i);
            for (int arm=0; arm<2; ++arm) {
                const int g=(arm+i)%2;
                auto before=clock();
                DNNWarm child;
                check(dnn_warm_child(g ? grouped : parent,i,j,child,2), "Cannot contract state");
                auto v=dnn_pool_bound(sub.A,sub.B,sub.C,sub.shift,cutoff,par,subrows,n,pc,&child,nullptr);
                double cpu=double(clock()-before)/CLOCKS_PER_SEC;
                check(isfinite(v.lb) && v.certificates && v.status!=DNN_ERROR, "Bad child certificate");
                cout<<"child "<<tag<<" "<<i<<" "<<j<<" "<<g<<" "<<v.iterations<<" "<<v.lb<<" "<<cpu<<endl;
            }
        }
    }
};

int main(int argc, char **argv) {
    try {
        check(argc==4, "Expected problem.dat parent.state cutoff");
        dnn_set_blas_threads(1);
        unique_ptr<QAP> q(readQAPLIB(argv[1]));
        check(q!=nullptr,"Problem missing");
        symmetrize_QAP(q.get());
        Trial t;
        t.q=q.get(); t.cutoff=stod(argv[3]);
        t.load(argv[2]);
        cout<<setprecision(17);
        string s;
        while (getline(cin,s)) {
            istringstream line(s);
            string tag;
            int col,k,m,i;
            check(bool(line>>tag>>col>>k>>m),"Missing probe specification");
            vector<int> ids;
            while (line>>i) ids.push_back(i);
            check(line.eof(),"Invalid member list");
            t.run(tag,col,k,m,ids);
        }
    } catch (const exception &e) {
        cerr<<e.what()<<endl;
        return 1;
    }
}
