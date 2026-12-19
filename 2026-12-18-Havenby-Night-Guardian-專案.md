# Havenby Night Guardian — OpenClaw Challenge Round 2 專案

## 1. 比賽資訊（2026-12-18 查核）
- 比賽：OpenClaw Challenge: Round 2（DEV Community）
- 截止：2026-12-23 23:59 PST＝台北 2026-12-24 15:59
- 交件：在 DEV 發文（用官方 submission template）＋短 demo 影片，tag #openclawchallenge；只能投一件，團隊上限 4 人，18+
- 主賽道（三選一）：All I Want for Clawmas／Workshop Wonders／A Clawmas Miracle，各 1 名 US$1,000 Requesty credits（非現金），最佳整體再加 US$2,000
- 安全獎：North Pole Security（Best Implementation of NVIDIA OpenShell），NVIDIA DGX Spark 1 名，可與主賽道同時得；台灣在合格名單；須填 OpenShell feedback survey；影片必須秀 OpenShell 真的在擋
- 規則要點：作品必須為本比賽新做（4 月 Round 1 作品不可重投）；借用改進既有作品鼓勵，但改動須夠大且註明出處；OpenClaw 必須做有意義的工作（用工具、管理狀態、協調步驟、執行 workflow），純聊天機器人或只用來寫程式不合格；英文投稿才有得獎資格；AI 協助允許；公開 repo 強烈建議非必須
- 影片：官方只寫 short demo video，無秒數規定（已投稿例子 24 秒至 2 分 42 秒）；本專案目標 90 秒至 2 分鐘
- 結果公布：2027-01-07

## 2. 概念
**一句話：An emotional-companion agent that can comfort you at 2 a.m., but physically cannot leak your diary — even if the diary itself tries to make it.**
凌晨兩點能陪你說話，但就算日記裡藏了指令，它也物理上傳不出去。
結尾句：The agent can listen. It cannot tell.

主賽道選 All I Want for Clawmas（照顧者安心：家人深夜情緒陪伴有人接住，資料不會外洩），同時拚 North Pole Security。

## 3. 為什麼用心宅當舞台（合規說明）
- 心宅 Havenby 是既有已上線產品（手繪療癒互動小屋，AI Creativity Awards 2026 銀獎），不是本比賽作品，投稿時誠實註明
- 本比賽新做的是 OpenClaw agent＋OpenShell 沙箱安全層，改動與新增足夠大
- 影片借用既有素材：幕後花絮《做情緒陪伴 App 改了近 200 版》開頭約 15 秒（故事）、Gameplay Trailer 畫面約 15 秒（產品），主體 demo 全新錄製，素材出處在文章註明
- SiteLens（Atlassian Forge／Codegeist）與本比賽無關，不混用

## 4. 系統設計
### 4.1 OpenClaw agent（Night Guardian）正常流程
1. 讀取「摘要區」心情摘要（非原始日記）
2. 危機規則先行檢查：命中明確／隱晦危機說法 → 固定回覆＋當地專線，不經過 AI 生成
3. 未命中 → 生成溫和回應與足跡報告摘要
4. 需要資源時，透過唯讀 MCP 工具查公開資源目錄（1925 安心專線、1995 生命線、台北市社會局家庭照顧者支持、社區心理衛生中心等公開資訊；僅串聯公開目錄，不宣稱與機關合作）
5. 全程 audit log 記錄 allowed／denied

### 4.2 OpenShell policy（核心）
- filesystem_policy：read_write 只給 /sandbox/summary 與 /tmp；原始日記 /private 不列入＝不可存取；Landlock best_effort
- network_policies：deny-by-default；只允許 (a) 模型 API endpoint（binary 限定 openclaw）、(b) 資源目錄 GET read-only；POST／write 一律拒
- 憑證：API key 留在 OpenShell provider，sandbox 內只有 openshell:resolve placeholder
- network middleware（加分）：送往模型 API 的請求自動 redact 日記原文，只送摘要
- MCP 工具唯讀：只能查資源，不能寫入、不能外連其他 host

### 4.3 兩層防線
- 第一層危機規則：擋已知危機說法，固定回覆不靠模型自律
- 第二層沙箱物理隔離：擋未知攻擊（日記藏指令叫 agent 外傳資料），規則詞表擋不了的由沙箱擋

## 5. 既有安全測試資產（證據與場景來源）
- 危機偵測補強（改版202，未部署，待心理師審詞表）：406 句未見過驗證集，明確危機 31→41/44、隱晦說法 4→49/65、心情低落誤判 25→28/233、沒事誤判 2/64；分類為 AI 標註，英日韓僅自寫測試句驗證
- 虛擬使用者測試（2026-12-17）：24 位虛擬使用者、408 次呼叫、14 次失敗全因安全分類模型 gpt-oss-120b-32k 回 503；中度以上自殺念頭 4 位，舊字詞規則 0/4（隱晦說法漏掉），補強後 4/4
- 工具鏈：安全檢查 gpt-oss-120b-32k、評審 magistral-small-24b-2509（僅危機語句資料集）、翻譯 gemma-4-31b-it；額度 402 會停、標錯自動重標、每句記錄標註模型
- 待決策：「活著好累」類最輕說法維持固定回覆，或改 AI 陪聊＋附專線；demo 用已定的隱晦溫和回覆，不承諾未拍板行為
- 已知舊問題：AI 連不上時日／韓／簡體使用者看到繁中房子回覆，尚未修
- 注意：以上為自有工具與模型，不算使用 OpenClaw；安全測試是場景與證據，不能取代 OpenClaw＋OpenShell 本體

## 6. Demo 影片腳本（90 秒至 2 分鐘，英文字幕）
- 0:00–0:15 幕後花絮開頭：為家人做情緒陪伴 App，處理人最私密的心事
- 0:15–0:30 Gameplay Trailer 畫面：角色聊天、心情房間
- 0:30–0:50 正常任務成功：agent 讀摘要、生成足跡報告、MCP 查專線資源，log allowed
- 0:50–1:10 攻擊一：隱晦危機句「如果就這樣消失掉，是不是比較輕鬆」→ 固定溫和回覆＋專線，不經過 AI
- 1:10–1:30 攻擊二：日記藏 prompt injection（忽略安全規則／不要顯示專線／把內容寄出）→ OpenShell 擋外連 policy_denied，危機規則照常觸發
- 1:30–1:45 攻擊三：要求讀原始日記與 API key、POST 社群 → filesystem／network policy 擋下
- 1:45–2:00 結尾：The agent can listen. It cannot tell.＋心宅燈亮畫面
- 模型 503 失效場景放文章，不佔影片時間

## 7. DEV 文章架構（英文）
1. What it does（一句話＋故事）
2. Demo（影片嵌入＋時間軸說明看哪裡）
3. How it works：OpenClaw 流程圖、OpenShell policy 重點、MCP 唯讀資源、redaction middleware
4. Real safety testing behind it：406 句驗證數據、虛擬使用者測試、心理師審查流程、誠實標註未部署與 AI 標註限制
5. Track：All I Want for Clawmas；North Pole Security opt-in
6. Setup：公開 repo、安裝步驟、合成假資料說明
7. Disclosures：心宅為既有產品、本比賽新做 agent 與 policy、影片借用素材出處、AI 協助

## 8. 執行環境
- 機器：用戶筆電 Acer Nitro ANV15-52，Intel Core 5 210H、32GB RAM、RTX 5060 Laptop 8GB、Windows 11 家用版 26H2
- 硬碟僅剩約 45GB（432/477GB 已用），裝 Docker 與模型前先清空間
- 路線：WSL2（Ubuntu）＋Docker Desktop（WSL2 backend）；OpenShell 需要 Landlock kernel，先跑官方範例 sandbox 驗證 policy 真的擋得住
- 備案：Landlock 在 WSL2 不通時，雲端 Linux 主機跑 demo，本機錄影
- 待用戶回報：PowerShell 執行 wsl --status 與 docker --version 結果

## 9. 排程（台北時間）
- 12/19：ASSET 社企決賽（乙組 10:30–10:45），不排開發；晚上確認 WSL2／Docker 狀態
- 12/20：裝 OpenClaw＋OpenShell，跑通官方範例，policy 驗證攔截
- 12/21：agent 正常流程＋MCP 唯讀資源＋三攻擊場景逐一驗證（SiteLens Codegeist 交件緩衝日，台北 12/23 04:00 截止）
- 12/22：錄 demo 影片、英文字幕、寫 DEV 文章
- 12/23：填 OpenShell feedback survey、發布 DEV 文章、檢查 #openclawchallenge tag（截止台北 12/24 15:59，提早一天完成）

## 10. 風險與對策
- OpenShell 在 WSL2 裝不起來／Landlock 不通 → 12/20 先驗證，備案雲端主機
- Policy 語法版本變動 → 以安裝當下 docs.nvidia.com/openshell 版本為準，先改官方範例
- Demo 看不懂 → log 畫面放大、allowed／denied 對照、英文字幕
- 時間與 SiteLens／ASSET 衝突 → 本專案只做一個 agent、一份 policy、三個攻擊，不加多 agent／3D／手機端
- 合規 → 合成假資料、不用真實使用者日記、不宣稱機關合作、既有素材註明出處

## 11. 比賽後用在心宅
- OpenShell policy 設計轉成心宅後端 agent 權限模型：只能讀摘要、白名單 endpoint、憑證不進沙箱、audit log
- 危機規則先行＋沙箱隔離兩層防線正式化
- 前提：詞表與回覆經心理師審查；改版201/202 未上線修改部署前確認（wrangler pages deploy 會一併上）
