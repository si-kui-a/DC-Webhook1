# 指令目錄

<!-- make_command_catalog: dirs=.; title=指令目錄 -->
本檔由 `make_command_catalog.py` 從各腳本開頭說明自動產生，不要手動編輯；改腳本說明後執行 `python make_command_catalog.py --recheck COMMANDS.md --write`。

| 腳本 | 用途 |
|---|---|
| `add_thu_event.py` | Add a Tunghai campus-activity registration email to the reminder list (jobs/thu_events.py). |
| `audit_exclude_rules.py` | scripts/audit_exclude_rules.py — 排除規則的稽核（唯一入口）。 |
| `auto_commit_internship_keywords.py` | scripts/auto_commit_internship_keywords.py — 每月排程，只commit+push config/internship_keywords.json一個檔案，直接進main分支，不走featur… |
| `build_labels.py` | Consolidate every hand-verified title label into one table (labels.csv). |
| `calibration_report.py` | Read-only calibration report: how accurate are the filters? |
| `check_encoding.py` | Fail if any tracked-area .py file is not valid UTF-8 (run by CI quality.yml). |
| `check_links.py` | Check recently fetched item links without rewriting original URLs. |
| `cloud_scheduler.py` | Hourly dispatcher for the GitHub Actions scheduler (replaces Windows Task Scheduler). |
| `delivery_failures.py` | scripts/delivery_failures.py — 推播結果統計（唯讀；用來確認 429/401 等失敗的真實分布）。 |
| `dev_knowledge_audit.py` | 「資深懶散工程師複查」的機械化版本。 |
| `discord_admin.py` | scripts/discord_admin.py — Discord 伺服器頻道/webhook 管理小工具。 |
| `install_hooks.py` | 安裝 pre-commit + pre-push hook。 |
| `pre_commit_guard.py` | git commit前的強制檢查，安裝於 .git/hooks/pre-commit（見 scripts/install_hooks.py）。 |
| `pre_push_guard.py` | git push前的強制檢查，安裝於 .git/hooks/pre-push（見 scripts/install_hooks.py / install_hooks_full.py）。 |
| `probe_cloud_reachability.py` | Probe which scrapers still work from a given network location. |
| `publish_mechanical_change.py` | scripts/publish_mechanical_change.py — 把「機械性/低風險清單增減」類變更(CLAUDE.md 2026-08-07訂定、範圍限定ip與study-companion的PR自動merge例外)從「… |
| `reminder_health.py` | One command to check the whole reminder pipeline (docs/operations/提醒推播流水線.md), read-only. |
| `run_profile_checks.py` | Run profile-specific offline checks without AI or network access. |
| `show_source_status.py` | 印出目前repo實際有哪些來源/頻道(2026-09-10新增)。 |
| `source_hitrate.py` | scripts/source_hitrate.py — 來源命中率（唯一入口；任何「命中率」都用本腳本輸出，不手算）。 |
| `verify_project_contract.py` | Offline contract check for repositories adopting the universal workflow. |

## 呼叫方式

### `add_thu_event.py`

```
python scripts/add_thu_event.py EMAIL.txt [EMAIL.txt ...] [--no-sync]
python scripts/add_thu_event.py - [--no-sync]        (email text on stdin; nothing saved but the activity)
python scripts/add_thu_event.py --list
python scripts/add_thu_event.py --sync                (re-upload the list; reminder_health.py says when)
python scripts/add_thu_event.py --json - [--no-sync]  (an appointment as JSON on stdin, own reminder times)
python scripts/add_thu_event.py --remove ID [--no-sync]
```

### `audit_exclude_rules.py`

```
python scripts/audit_exclude_rules.py            # 報告；結構／案例有錯 exit 1
python scripts/audit_exclude_rules.py --corpus   # 另列語料回放明細
```

### `auto_commit_internship_keywords.py`

```
python auto_commit_internship_keywords.py   (不需參數)
```

### `build_labels.py`

```
python scripts/build_labels.py            # print per-domain counts
python scripts/build_labels.py --write    # write work/labels.csv
```

### `calibration_report.py`

```
python scripts/calibration_report.py                 # labels + DB (data.db)
python scripts/calibration_report.py --month 2026-12 # blind sample month
python scripts/calibration_report.py --no-db         # labels only
```

### `check_encoding.py`

```
python scripts/check_encoding.py
```

### `check_links.py`

```
python check_links.py [--limit] [--days]   (由參數定義推導)
```

### `cloud_scheduler.py`

```
python scripts/cloud_scheduler.py [--dry-run] [--only TASK ...] [--force] [--now ISO] [--mark-done-today]
```

### `delivery_failures.py`

```
python scripts/delivery_failures.py             # 近 14 天
python scripts/delivery_failures.py --days 30
```

### `dev_knowledge_audit.py`

```
`python scripts/dev_knowledge_audit.py`（純stdlib，不用裝
```

### `discord_admin.py`

```
python scripts/discord_admin.py list-channels
python scripts/discord_admin.py create-channel --name "總經指標追蹤"
python scripts/discord_admin.py create-webhook --channel-id 123456789 --name "總經指標追蹤"
python scripts/discord_admin.py delete-webhook --webhook-id 123456789
python scripts/discord_admin.py rotate-webhook --env-key WEBHOOK_INSTITUTIONAL_TSMC
```

### `install_hooks.py`

```
python scripts/install_hooks.py      在repo根目錄執行一次，安裝pre-commit與pre-push
```

### `pre_commit_guard.py`

```
由 .git/hooks/pre-commit 自動呼叫（python scripts/install_hooks.py 安裝）
python scripts/pre_commit_guard.py   手動對目前暫存區跑一次同樣的檢查
```

### `pre_push_guard.py`

```
由 .git/hooks/pre-push 自動呼叫（python scripts/install_hooks.py 安裝），git傳入remote名稱與URL
```

### `probe_cloud_reachability.py`

```
python scripts/probe_cloud_reachability.py
```

### `publish_mechanical_change.py`

```
python scripts/publish_mechanical_change.py \
--files config/internship_keywords.json test/test_foo.py \
--branch chore/some-change \
--commit-title "chore(internship): exclude XX listings" \
--commit-body "Why..." \
--pr-title "chore(internship): 排除XX類" \
--pr-body "PR說明..." \
```

### `reminder_health.py`

```
python scripts/reminder_health.py [--days-ahead 7]
```

### `run_profile_checks.py`

```
python run_profile_checks.py [--root] [--profile] [--ai-required] [--json]   (由參數定義推導)
```

### `show_source_status.py`

```
python show_source_status.py   (不需參數)
```

### `source_hitrate.py`

```
python scripts/source_hitrate.py                       # 讀 data.db，列兩個類別
python scripts/source_hitrate.py --category internship
python scripts/source_hitrate.py --trial items.json --category scholarship [--gate]
試跑模式：items.json 為 [{"title":..,"_filter_text":..(可選)}, ...]，
用正式的過濾管線算候選來源的命中率；不低於「同類別現有來源中位數」
才 exit 0（否則 exit 1）。--gate 表示像 RICH 那樣跳過關鍵字計分
（internship 專用）。
以下情況判「不可判定」並 exit 1：樣本 < MIN_TRIAL；或 internship
非 --gate 時，過半命中只是「沒沾到實習字眼的非實習職缺」（求職頻道
規則對外語來源幾乎全收，命中率無鑑別力；Arbeitnow 99.4%、Wantedly
95.2% 都是這樣假通過）。
```

### `verify_project_contract.py`

```
python verify_project_contract.py [--root] [--profile-file] [--json]   (由參數定義推導)
```
