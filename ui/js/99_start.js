/* ---------- 시작 ---------- */
refreshOpt().catch(()=>{}).then(()=>{loadPlan(false);loadGroups(false);loadTrash();pollJob();initSettings()});
