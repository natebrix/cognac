  // Experiment hook (Track 4 anatomy): forced row branching order via QAP_FORCED_ROWS
  if (const char *forced = std::getenv("QAP_FORCED_ROWS")) {
    if (forced[0]) {
      const char *p = forced;
      while (*p) {
        while (*p == ',' || *p == ' ' || *p == ';') p++;
        if (!*p) break;
        int r = std::atoi(p);
        while (*p && *p != ',' && *p != ' ' && *p != ';') p++;
        if (r >= 0 && r < assign.n && assign.p[r] <= NONE) {
          int di = 0;
          for (int i = 0; i < r; i++) if (assign.p[i] <= NONE) di++;
          chose_row = true;
          row_in_U = di;
          row_in_assign = r;
          return;
        }
      }
    }
  }
