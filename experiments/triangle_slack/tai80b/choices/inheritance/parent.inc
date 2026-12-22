          // Evaluate two starts from the parent alone. Never read a child bound.
          if (node.depth == atoi(getenv("TEST_DEPTH"))) {
            const auto begin = clock();
            const int N = m + 1, dim = 1 + N*N, r = 1 + di*N + dj;
            const double *y = pw.Y.data();
            if (pw.Y.size() != size_t(dim)*dim) exit(2);
            const double mass = y[size_t(r)*dim+r];
            double delta = 0, defect[2] = {};
            std::vector<double> cols(2*N);
            auto clip = [](double v) { return std::min(1.,std::max(0.,v)); };
            for (int i=0; i<N; ++i) if (i != di) {
              double rows[2] = {};
              for (int j=0; j<N; ++j) if (j != dj) {
                const int cell = 1 + i*N+j;
                const double a = clip(y[cell]);
                const double b = mass >= .05 ? clip(y[size_t(r)*dim+cell]/mass) : a;
                rows[0] += a; rows[1] += b;
                cols[j] += a; cols[j+N] += b;
                delta += (a-b)*(a-b);
              }
              for (int z=0;z<2;++z) defect[z] += (1-rows[z])*(1-rows[z]);
            }
            for (int j=0;j<N;++j) if (j != dj) for (int z=0;z<2;++z) {
              const double d = 1 - cols[z*N+j];
              defect[z] += d*d;
            }
            const double cpu = double(clock()-begin)/CLOCKS_PER_SEC;
            fprintf(stderr,"pair %s %.17g %.17g %.17g %.17g %.8f\n", trace_fixes(node).c_str(),
                    mass,defect[0],defect[1],delta,cpu);
            if (getenv("RESTRICT_Y")) how = 1;
          }
