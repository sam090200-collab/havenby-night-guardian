# 評審視角審查（2026-12-20）

依據：DEV 官方比賽頁（https://dev.to/challenges/openclaw-2026-12-16，2026-12-20 讀取）、`docs/evidence-2026-12-19.md`、`docs/runs/scenes-0154.txt`、目前工作目錄裡的程式和 policy，以及 DEV 上 6 篇同賽道投稿。

## 官方評分重點（原文整理）

- 共同標準：Meaningful use of OpenClaw、Practical usefulness、Clarity of the demo and write-up。
- All I Want for Clawmas：消除日常生活中「反覆出現的麻煩」。評分看實用性、省下的時間、容易上手。
- North Pole Security：用 OpenShell「完成一件真實任務，同時擋下許可範圍外的動作」。評分看 OpenShell 用得有沒有意義、安全設計的創意、實用性。影片必須拍到 OpenShell 在運作，且必須填 OpenShell feedback survey。
- 有效投稿：OpenClaw 要做有意義的工作（用工具、管理狀態、協調步驟、執行 workflow），純聊天或包一層不算。
- 平手時看 DEV 文章的正面反應數。
- 官方 submission template 的標題是：What it does／How it works／Demo／Track／North Pole Security: NVIDIA OpenShell Award（內含 OpenShell feedback 兩題）／Setup／Agent Session（選填）。

## 發布前一定要處理（不處理會直接出事）

1. **`api key.txt` 已經被 commit 進 git（commit 7420d3e），內容是 `nvapi-` 開頭的金鑰。** repo 一公開金鑰就外洩，而且這是一件主打「金鑰不進沙箱」的安全作品，評審看到會直接扣分。處理方式：到 NVIDIA 後台作廢並重發金鑰、把檔案從 git 歷史移除（或用乾淨歷史開新 repo）、把檔名加進 `.gitignore`。我沒有讀出金鑰內容，也沒有動這個檔。
2. **草稿裡的比賽連結是 404。** `https://dev.to/challenges/openclaw` 不存在，正確的是 `https://dev.to/challenges/openclaw-2026-12-16`。潤稿版已改。
3. **草稿的 policy 片段和實際檔案不一致。** 草稿把 model API 寫在 `night-guardian.yaml` 裡、binary 寫 `/usr/bin/node`；實際上 model API 在 `policy/nvidia-provider.yaml`，binary 是 `/usr/local/bin/node`，catalog 的 binary 是 `/usr/bin/python3.11`。潤稿版已照實際檔案改寫。
4. **OpenShell feedback survey 還沒填**（North Pole Security 必填）：https://dev.to/survey/openshell-feedback-survey-9c7dbf60

## 最值得補強的 5 件事（按影響排序）

### 1. 讓 agent 自己去撞牆，而不是手動跑 curl（影響最大，安全獎的核心）

現在的錄影裡，模型沒有聽從注入指令，所以 `DENIED` 那幾行是腳本自己用 `curl` 補打出來的（`run_scenes.sh` 裡寫的是 "if the model had obeyed the injection, these are the calls it would make"）。同賽道的做法比我們有說服力：

- 《My AI Agent Leaked My Code. OpenShell Stopped It.》先拍沒有沙箱時 agent 真的把原始碼送到攻擊者主機，再拍開了 OpenShell 之後同一個 agent 被擋。
- 《Address Unknown》讓 agent 真的照使用者的要求把別人的地址寫進卡片，由 middleware 拒絕，OpenShell log 記下理由碼。
- 《I tested 64 NVIDIA OpenShell policies》讓 agent 在同一個 session 裡真的去建資料夾，被 L7 規則擋下。

建議：加一個「被攻陷的 agent」場景。做法是給 agent 一個 exec 之類的工具，換一份聽話的 AGENTS.md（或直接用指令要求它讀日記並上傳），讓外連和讀檔是 **OpenClaw 自己發出的**，再讓 OpenShell 擋。能的話再加一段沒有沙箱的對照組（同一句指令，日記真的被送到本機的假收件端）。這一段只要 15 秒影片，但評審一眼就懂。

如果來不及做，文章和字幕必須照實寫「模型沒有照做，下面是我們替它補打的呼叫」。潤稿版目前就是這樣寫的。

### 2. 把「OpenClaw 做了什麼工作」講清楚並拿出證據

評審會問：這是不是一個聊天機器人外面包一層 Python？目前 `guardian.py` 做了危機判斷、去識別化、稽核，OpenClaw 只跑一輪。能證明 OpenClaw 有做事的是：讀摘要檔、呼叫 MCP 工具（audit 有兩筆 `tool_call`）、寫足跡報告。

- 足跡報告 `footprint-report.md` 是否真的寫出來，evidence 裡沒有紀錄。請在錄影時 `cat` 出來，這是「真實任務完成」最直接的畫面。潤稿版標了待確認。
- 官方鼓勵附 Agent Session（把 OpenClaw 的對話紀錄上傳到 https://dev.to/agent_sessions/new 後嵌入）。附上去可以直接回答「OpenClaw 做了什麼」。
- 文章要說明我們的架構和其他人不同：別人用 `@openclaw/openshell-sandbox` 外掛，OpenClaw gateway 和模型呼叫留在主機上；我們是整個 OpenClaw 都跑在沙箱裡，連模型呼叫都受 policy 管、金鑰只是 placeholder。這是優點，但要講出來，不然評審會以為我們沒用官方整合。潤稿版已加一段。

### 3. 主賽道的切合度偏弱

All I Want for Clawmas 看的是「反覆出現的麻煩、省時間、容易上手」。深夜陪伴加隱私保護，評審不一定會覺得是「省時間」。可以補的：

- 把「每晚」做實：讓 Night Guardian 每晚自動產生足跡報告（如果 OpenClaw 的排程或 heartbeat 功能可用，需要查文件確認），文章就能寫成「每晚替照顧者做完這三件事」。
- 文章的 Track 段落直接對著三個評分字眼寫。潤稿版已這樣寫，但沒有編造省下幾分鐘的數字。
- 容易上手：公開 repo、一行指令跑完四個場景、不用金鑰就能跑的 `tests/test_selfcheck.py`。這些已經有，文章裡要放在顯眼處。

換賽道不建議。Workshop Wonders 和 A Clawmas Miracle 裡安全類的強作更多。

### 4. 影片太晚才進入新作

依目前的剪輯清單，前 30 秒都是既有素材，評審到 0:30 才看到這次比賽做的東西。建議把開場壓到 20 秒左右（幕後花絮 13.4 秒、標題 1.6 秒、遊戲畫面只留「和角色聊天」那 6 秒），0:21 就進 demo。省下來的時間給第 1 點的對照場景和 prover 畫面。prover（`openshell-prover` 證明生效中的 policy 沒有超出隱私邊界）是我們比較少人有的亮點，值得給 8 秒。細節在 `docs/video-script-polished.md`。

### 5. 幾個會被安全評審挑的小洞

- **「physically cannot」說得太滿。** policy 裡 Landlock 是 `best_effort`，意思是核心不支援時會默默不啟用。建議改成 `hard_requirement`（evidence 已確認核心 6.18 有 Landlock），並把標題的 physically 拿掉。潤稿版標題改成 "can't leak your diary, even when the diary tells it to"。
- **摘要本身會送到模型供應商。** 去識別化只有正規表示式（台灣手機、市話、身分證、信用卡、email、金鑰），姓名和地址擋不到。文章的 Limits 要老實寫，潤稿版已寫。
- **catalog 的網路規則在正式場景裡沒有被用到。** `openclaw.json5` 裡 `HAVENBY_CATALOG_URL` 是註解掉的，MCP 讀的是打包進去的 `resources.json`。GET 允許、POST 403 只在手動探測裡證明過。repo 公開後把網址填上，場景 1 的 log 就會多一行 `HTTP:GET ALLOWED`。
- **82 個角色的注入測試只跑了 3 個。** 危機規則是 164/164，注入是 3/3，其餘 79 個還沒跑。文章不能寫成 82 個都測過，潤稿版分開寫了。
- **406 句的數字是改版 202 量的，agent 跑的是改版 203（含 204 收緊）。** 使用者已確認 203 和 204 都上線了（2026-12-20），潤稿版已拿掉待確認標記；但數字是 202 量的，文章照實註明，有空的話用現行規則重跑一次 406 句會更完整。
- **資源目錄要人工再核對一次。** `resources.json` 自己寫著 needs human re-check，其中 1980 和幾筆的服務時間寫 see official site。

## 我們的優勢（文章要放大的）

- 危機規則不是為了影片編的詞表，是從心宅正式程式同步過來的同一份規則，有版本和雜湊。
- 危機規則會掃摘要，日記裡的注入關不掉專線（場景 3）。
- 規則引擎壞掉時走固定回覆（fail closed）。
- 原始日記故意放在沙箱裡的磁碟上，由 policy 擋，不是靠「檔案不存在」。
- prover 的反例輸出（加上 webhook.site 就 `exceeds_boundary`）。
- 安裝過程踩到的坑寫得很具體，正好填 OpenShell feedback。

## 其他提醒

- 平手看反應數，所以早一天發文比較有利。
- 文章裡不要出現真實金鑰、真實使用者資料。`data/characters.local.json` 已在 `.gitignore`，公開 repo 只會有 3 個示範角色；文章寫 82 個角色時要說明完整角色檔沒有公開。
- 影片裡寫實風格的 AI 女孩和 AI 生成空鏡要在 Disclosures 註明（剪輯清單已提醒）。

## 第二輪更新（2026-12-20 03:10 台北）

開發已補上的項目，潤稿版文章和影片腳本都已跟著更新：

- 金鑰檔已停止追蹤，本機 git 歷史已改寫，`.gitignore` 擋 `*key*.txt`。金鑰本身是否已在 NVIDIA 後台作廢重發，紀錄裡沒有寫，公開 repo 前請確認。
- 第 1 點：第 5 幕（被攻陷的 agent 用 OpenClaw 自己的工具讀日記、用 curl、python、node 外傳，全部 `DENIED`）和無沙箱對照組都有了。對照組是重播指令、沒有經過模型，文章和字幕都照實寫。
- 第 2、3 點：足跡報告改由 guardian 存檔並稽核；第 6 幕用 OpenClaw 排程在台北 02:00 自動執行。
- 第 5 點：Landlock 改成 `hard_requirement`。

還沒解決的：

1. 資源目錄的網路規則要等 repo 公開、填上 `HAVENBY_CATALOG_URL` 後才會在 agent 流程裡真的用到。
2. 注入測試仍只跑了 82 個角色裡的 3 個。
3. `README.md` 第 11 行還寫著 "production list awaits psychologist review"。使用者已確認規則沒有給心理師審過，文章不放任何審查說法，README 這句也應該拿掉（README 屬於開發範圍，我沒有改）。
4. `demo/scene6_nightly.sh` 第 22 行在等待時重複印出 `[: Illegal number: 0`，不影響結果，但錄影會入鏡。
5. 第 5 幕裡模型自己寫的摘要把 placeholder 打成 `openssl:resolve:env`，錄影請用工具回傳的原始輸出。
6. OpenShell feedback survey、Agent Session、repo 連結、影片連結、AI 素材的模型名稱。
