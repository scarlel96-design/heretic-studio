// @ts-nocheck
// Extracted from heretic_studio.html for strict CSP (no 'unsafe-inline' in script-src).
const APP_VERSION = '0.4.0-rc.1';
    (function () {
      const params = new URLSearchParams(location.search);
      if (params.get('embed') === '1') document.documentElement.classList.add('embed-shell');
      let session = { baseUrl: '', token: '', error: '' };
      try {
        const parentSession = window.parent && window.parent !== window ? window.parent.__HERETIC_SESSION__ : null;
        if (parentSession && typeof parentSession.baseUrl === 'string' && typeof parentSession.token === 'string') {
          session = {
            baseUrl: parentSession.baseUrl,
            token: parentSession.token,
            error: typeof parentSession.error === 'string' ? parentSession.error : ''
          };
        }
      } catch (e) {}
      window.HERETIC_STUDIO_TOKEN = session.token;
      window.HERETIC_STUDIO_BASE = session.baseUrl.replace(/\/$/, '');
      window.HERETIC_STUDIO_ERROR = session.error;
    })();

    // Embedded locale dictionaries matching gui/locales/*.json verbatim for standalone Canvas/offline safety
    const LOCALES = {
  "ko-KR": {
    "app.name": "Heretic Studio",
    "app.version_label": "v{version}",
    "app.mode_preview": "스탠드얼론 프리뷰",
    "app.mode_connected": "백엔드 연결됨 ({accel})",
    "app.mode_error": "백엔드 오류",
    "app.mode_disconnected": "백엔드 연결 끊김",
    "window.minimize": "최소화",
    "window.maximize": "최대화 / 복원",
    "window.close": "닫기",
    "nav.quick": "퀵 컨트롤",
    "nav.lab": "Modifier & Scorer",
    "nav.trials": "Optuna 분석",
    "nav.config": "TOML / CLI / 로그",
    "nav.ecosystem": "생태계 및 업데이트",
    "nav_short.quick": "퀵",
    "nav_short.lab": "엔진",
    "nav_short.trials": "분석",
    "nav_short.config": "TOML",
    "nav_short.ecosystem": "업데이트",
    "header.quick_title": "퀵 컨트롤",
    "header.quick_sub": "핵심 Heretic v2.x 파라미터를 한 화면에서 즉시 조정합니다.",
    "header.lab_title": "Modifier & Scorer 랩",
    "header.lab_sub": "ARA / Abliteration 엔진과 평가기 플러그인을 구성합니다.",
    "header.trials_title": "Optuna 분석 및 재현",
    "header.trials_sub": "파레토 프론티어 미리보기와 reproduce.json 매니페스트를 관리합니다.",
    "header.config_title": "TOML / CLI / 로그",
    "header.config_sub": "Heretic v2.x config.toml 생성 및 실행 로그를 확인합니다.",
    "header.ecosystem_title": "생태계 및 업데이트",
    "header.ecosystem_sub": "버전 동기화, 로컬 백엔드 상태, 엔지니어링 표준을 확인합니다.",
    "header.run_sim": "시뮬레이션 실행",
    "header.run_job": "Dry-Run 실행",
    "header.run_live": "실제 실행",
    "header.cancel_job": "작업 취소",
    "theme.light": "라이트",
    "theme.dark": "다크",
    "theme.system": "시스템",
    "theme.label": "테마",
    "lang.auto": "자동 (시스템)",
    "lang.label": "언어",
    "sidebar.backend_status": "백엔드",
    "sidebar.branch": "브랜치",
    "sidebar.privacy_blur": "화면 보호 블러",
    "sidebar.status_preview": "프리뷰",
    "sidebar.status_connected": "연결됨",
    "sidebar.status_error": "오류",
    "sidebar.status_disconnected": "연결 끊김",
    "quick.banner_preview": "현재 스탠드얼론 프리뷰 모드입니다. 로컬에서 gui/desktop.py를 실행하면 heretic CLI와 실시간 SSE 로그가 연결됩니다.",
    "quick.model_section": "대상 모델 및 프리셋",
    "quick.schema_badge": "Heretic 2.x 스키마",
    "quick.model_label": "Hugging Face 모델 ID 또는 로컬 경로",
    "quick.validate_btn": "경로 검증",
    "quick.presets_label": "공식 프리셋 (config.*.toml)",
    "quick.quant_title": "4비트 양자화 (bnb_4bit)",
    "quick.quant_desc": "VRAM 사용량을 줄이는 대신 약간의 정확도 손실이 있을 수 있습니다.",
    "quick.modifier_title": "Modifier 엔진",
    "quick.modifier_desc": "ARA(기본값) 또는 Abliteration",
    "quick.summary_title": "실행 요약 및 예상 리소스",
    "quick.status_idle": "대기 중",
    "quick.status_running": "실행 중 (데모)",
    "quick.status_done": "완료 (데모)",
    "quick.kpi_trials": "Optuna 시행 횟수",
    "quick.kpi_scorers": "활성 Scorer",
    "quick.kpi_modifier": "Modifier",
    "quick.kpi_eta": "예상 소요 (4B/3090)",
    "quick.progress_ready": "준비 완료",
    "quick.btn_view_cli": "CLI / 로그 보기",
    "quick.btn_copy_cmd": "명령 복사",
    "quick.compat_title": "Heretic v2.x 호환성 가드",
    "quick.compat_body": "Heretic v1.x 설정 키는 v2.x와 호환되지 않습니다. 이 앱은 v2.x 플러그인 스키마 기준 TOML만 검증하고 생성합니다.",
    "quick.banner_connected": "로컬 백엔드에 연결되었습니다 ({accel}). 안전한 Dry-Run, 실제 Heretic 실행 및 실시간 SSE 로그가 준비되었습니다.",
    "quick.banner_error": "로컬 백엔드 시작에 실패했습니다: {error}",
    "quick.banner_disconnected": "로컬 백엔드와 연결이 끊어졌습니다. 연결 확인을 누르거나 앱을 다시 시작하세요.",
    "quick.status_starting": "시작 중...",
    "quick.status_job_running": "실행 중 ({mode})",
    "quick.status_job_completed": "완료 ({mode})",
    "quick.status_job_failed": "오류 ({mode})",
    "quick.status_job_cancelled": "사용자 취소",
    "quick.status_disconnected": "연결 끊김",
    "quick.progress_live_running": "백엔드 작업 실행 중 (로그 {count}줄 · 진행률 미제공)",
    "quick.progress_live_done": "작업 완료 (종료 코드 {code})",
    "quick.progress_live_failed": "작업 오류: {detail}",
    "quick.progress_live_cancelled": "사용자 요청으로 작업이 취소되었습니다",
    "quick.progress_disconnected": "실행 중 백엔드 연결이 끊어졌습니다",
    "quick.progress_blocked": "백엔드가 연결되지 않아 실제 실행이 차단되었습니다",
    "quick.mode_dry_run": "Dry-Run",
    "quick.mode_live": "실제 CLI",
    "quick.mode_demo": "데모",
    "updates.title": "업데이트 및 업스트림 동기화",
    "updates.desc": "원격 코드를 자동 실행하지 않고 HTTPS GitHub Releases에서 최신 버전을 안전하게 확인합니다.",
    "updates.check_btn": "업데이트 확인",
    "updates.checking": "확인 중...",
    "updates.col_studio": "Studio GUI 릴리스",
    "updates.col_local_cli": "로컬 heretic CLI",
    "updates.col_upstream": "업스트림 p-e-w/heretic",
    "updates.not_installed": "미설치",
    "updates.unverified": "미확인",
    "updates.manual_title": "수동 안전 업데이트 명령",
    "ecosystem.backend_title": "로컬 백엔드 브리지",
    "ecosystem.backend_sub": "FastAPI · 127.0.0.1 전용 · shell=False",
    "ecosystem.probe_btn": "연결 확인",
    "ecosystem.blood_title": "anomalyco/blood CLI",
    "ecosystem.blood_sub": "로그 및 매니페스트 보조 도구",
    "ecosystem.blood_desc": "ML과 보안 코어는 Python/PyTorch 및 감사 완료된 cryptography로 유지하고, 순수 Blood CLI 도구(bjq, bgrep)만 고속 조회 보조로 선택 연동합니다.",
    "ecosystem.tokens_title": "디자인 토큰 및 표준",
    "ecosystem.reduce_motion": "모션 최소화",
    "actions.copy": "복사",
    "actions.save": "저장",
    "actions.refresh": "새로고침",
    "actions.dryrun": "드라이런",
    "actions.clear": "지우기",
    "actions.copied": "{item} 복사 완료",
    "actions.saved": "{item} 저장 완료",
    "models.title": "모델 브라우저 및 VRAM 가이드",
    "models.search_placeholder": "Hugging Face 모델 검색 (예: Qwen, Llama, Mistral)",
    "models.sort_downloads": "다운로드순",
    "models.sort_likes": "좋아요순",
    "models.gated_all": "전체 접근",
    "models.gated_open": "공개 모델만",
    "models.gated_only": "승인 필요만",
    "models.tier_all": "전체 용량",
    "models.tier_6_8": "6–8 GB VRAM",
    "models.tier_12": "12 GB VRAM",
    "models.tier_24": "24 GB VRAM",
    "models.offline_notice": "스탠드얼론/오프라인 모드: 추천 시작 모델을 표시합니다. 로컬 백엔드를 연결하면 실시간 Hugging Face 검색을 사용할 수 있습니다.",
    "models.live_notice": "Hugging Face API 실시간 결과 ({count}개).",
    "models.manual_toggle": "owner/repo 직접 입력 (고급)",
    "models.selected_badge": "선택됨",
    "models.select_btn": "모델 선택",
    "models.gated_badge": "승인 필요",
    "models.open_badge": "공개",
    "models.fit_comfortable": "여유 (FP16)",
    "models.fit_4bit": "4비트 권장",
    "models.fit_too_large": "용량 초과",
    "models.fit_unknown": "크기 미확인",
    "models.est_label": "추정 {fp16} GB FP16 · {q4} GB 4비트",
    "models.empty_results": "조건에 맞는 모델이 없습니다.",
    "models.loading": "Hugging Face 검색 중...",
    "models.connected_ready": "백엔드 연결됨: 검색어를 입력하거나 필터를 바꾸면 실시간 Hugging Face 검색을 실행합니다."
  },
  "en": {
    "app.name": "Heretic Studio",
    "app.version_label": "v{version}",
    "app.mode_preview": "Standalone Preview",
    "app.mode_connected": "Backend Connected ({accel})",
    "app.mode_error": "Backend Error",
    "app.mode_disconnected": "Backend Disconnected",
    "window.minimize": "Minimize",
    "window.maximize": "Maximize / Restore",
    "window.close": "Close",
    "nav.quick": "Quick Controls",
    "nav.lab": "Modifier & Scorer",
    "nav.trials": "Optuna Analytics",
    "nav.config": "TOML / CLI / Logs",
    "nav.ecosystem": "Ecosystem & Updates",
    "nav_short.quick": "Quick",
    "nav_short.lab": "Engine",
    "nav_short.trials": "Trials",
    "nav_short.config": "TOML",
    "nav_short.ecosystem": "Updates",
    "header.quick_title": "Quick Controls",
    "header.quick_sub": "Adjust core Heretic v2.x parameters on one screen.",
    "header.lab_title": "Modifier & Scorer Lab",
    "header.lab_sub": "Configure ARA / Abliteration and scorer plugins.",
    "header.trials_title": "Optuna Analytics & Repro",
    "header.trials_sub": "Pareto frontier preview and reproduce.json manifest.",
    "header.config_title": "TOML / CLI / Logs",
    "header.config_sub": "Generate Heretic v2.x config.toml and stream logs.",
    "header.ecosystem_title": "Ecosystem & Updates",
    "header.ecosystem_sub": "Version sync, local backend health, and standards.",
    "header.run_sim": "Run Simulation",
    "header.run_job": "Run Dry-Run",
    "header.run_live": "Run Heretic",
    "header.cancel_job": "Cancel Job",
    "theme.light": "Light",
    "theme.dark": "Dark",
    "theme.system": "System",
    "theme.label": "Theme",
    "lang.auto": "Auto (System)",
    "lang.label": "Language",
    "sidebar.backend_status": "Backend",
    "sidebar.branch": "Branch",
    "sidebar.privacy_blur": "Privacy Blur",
    "sidebar.status_preview": "Preview",
    "sidebar.status_connected": "Connected",
    "sidebar.status_error": "Error",
    "sidebar.status_disconnected": "Disconnected",
    "quick.banner_preview": "Running in standalone preview mode. Launch gui/desktop.py locally to connect the heretic CLI and live SSE logs.",
    "quick.model_section": "Target Model & Preset",
    "quick.schema_badge": "Heretic 2.x Schema",
    "quick.model_label": "Hugging Face Model ID or Local Path",
    "quick.validate_btn": "Validate",
    "quick.presets_label": "Official Presets (config.*.toml)",
    "quick.quant_title": "4-bit Quantization (bnb_4bit)",
    "quick.quant_desc": "Lower VRAM usage with minor accuracy trade-off",
    "quick.modifier_title": "Modifier Engine",
    "quick.modifier_desc": "ARA (default) or Abliteration",
    "quick.summary_title": "Run Summary & Estimate",
    "quick.status_idle": "Idle",
    "quick.status_running": "Running (Demo)",
    "quick.status_done": "Done (Demo)",
    "quick.kpi_trials": "Optuna Trials",
    "quick.kpi_scorers": "Active Scorers",
    "quick.kpi_modifier": "Modifier",
    "quick.kpi_eta": "Est. Time (4B/3090)",
    "quick.progress_ready": "Ready",
    "quick.btn_view_cli": "CLI / Logs",
    "quick.btn_copy_cmd": "Copy Command",
    "quick.compat_title": "Heretic v2.x Compatibility Guard",
    "quick.compat_body": "Heretic v1.x configuration keys are incompatible with v2.x. This studio validates and generates v2.x plugin schema TOML only.",
    "quick.banner_connected": "Connected to local backend ({accel}). Safe dry-run, live Heretic execution, and SSE logs are ready.",
    "quick.banner_error": "Local backend failed to start: {error}",
    "quick.banner_disconnected": "Connection to the local backend was lost. Check connection or restart Heretic Studio.",
    "quick.status_starting": "Starting...",
    "quick.status_job_running": "Running ({mode})",
    "quick.status_job_completed": "Completed ({mode})",
    "quick.status_job_failed": "Failed ({mode})",
    "quick.status_job_cancelled": "Cancelled by user",
    "quick.status_disconnected": "Disconnected",
    "quick.progress_live_running": "Backend job running ({count} log lines · indeterminate progress)",
    "quick.progress_live_done": "Job completed (exit {code})",
    "quick.progress_live_failed": "Job failed: {detail}",
    "quick.progress_live_cancelled": "Job cancelled by user",
    "quick.progress_disconnected": "Backend connection lost during execution",
    "quick.progress_blocked": "Backend not connected — real execution is blocked",
    "quick.mode_dry_run": "Dry-Run",
    "quick.mode_live": "Live CLI",
    "quick.mode_demo": "Demo",
    "updates.title": "Updates & Upstream Sync",
    "updates.desc": "Checks GitHub Releases safely over HTTPS without executing remote code.",
    "updates.check_btn": "Check Updates",
    "updates.checking": "Checking...",
    "updates.col_studio": "Studio GUI Release",
    "updates.col_local_cli": "Local heretic CLI",
    "updates.col_upstream": "Upstream p-e-w/heretic",
    "updates.not_installed": "Not installed",
    "updates.unverified": "Not checked",
    "updates.manual_title": "Guided Manual Update Commands",
    "ecosystem.backend_title": "Local Backend Bridge",
    "ecosystem.backend_sub": "FastAPI · 127.0.0.1 only · no shell=True",
    "ecosystem.probe_btn": "Check Connection",
    "ecosystem.blood_title": "anomalyco/blood CLI",
    "ecosystem.blood_sub": "Optional log & manifest utilities",
    "ecosystem.blood_desc": "ML and security run on Python/PyTorch and audited cryptography. Standalone Blood CLI tools (bjq, bgrep) are optional helpers for fast inspection.",
    "ecosystem.tokens_title": "Design Tokens & Standards",
    "ecosystem.reduce_motion": "Reduce Motion",
    "actions.copy": "Copy",
    "actions.save": "Save",
    "actions.refresh": "Refresh",
    "actions.dryrun": "Dry Run",
    "actions.clear": "Clear",
    "actions.copied": "{item} copied",
    "actions.saved": "{item} saved",
    "models.title": "Model Picker & VRAM Guide",
    "models.search_placeholder": "Search Hugging Face models (e.g. Qwen, Llama, Mistral)",
    "models.sort_downloads": "Most downloads",
    "models.sort_likes": "Most likes",
    "models.gated_all": "All access",
    "models.gated_open": "Open only",
    "models.gated_only": "Gated only",
    "models.tier_all": "All tiers",
    "models.tier_6_8": "6–8 GB VRAM",
    "models.tier_12": "12 GB VRAM",
    "models.tier_24": "24 GB VRAM",
    "models.offline_notice": "Standalone/offline mode: showing curated starter models. Connect local backend for live Hugging Face search.",
    "models.live_notice": "Showing live results from Hugging Face API ({count}).",
    "models.manual_toggle": "Manual owner/repo input (advanced)",
    "models.selected_badge": "Selected",
    "models.select_btn": "Use model",
    "models.gated_badge": "Gated",
    "models.open_badge": "Open",
    "models.fit_comfortable": "Comfortable (FP16)",
    "models.fit_4bit": "4-bit Recommended",
    "models.fit_too_large": "Too Large",
    "models.fit_unknown": "Size Unknown",
    "models.est_label": "Est. {fp16} GB FP16 · {q4} GB 4-bit",
    "models.empty_results": "No models matched your filter.",
    "models.loading": "Searching Hugging Face...",
    "models.connected_ready": "Backend connected: type a query or change filters to search Hugging Face live."
  },
  "ja": {
    "app.name": "Heretic Studio",
    "app.version_label": "v{version}",
    "app.mode_preview": "スタンドアロンプレビュー",
    "app.mode_connected": "バックエンド接続済み ({accel})",
    "app.mode_error": "バックエンドエラー",
    "app.mode_disconnected": "バックエンド切断",
    "window.minimize": "最小化",
    "window.maximize": "最大化 / 元に戻す",
    "window.close": "閉じる",
    "nav.quick": "クイック設定",
    "nav.lab": "Modifier & Scorer",
    "nav.trials": "Optuna 分析",
    "nav.config": "TOML / CLI / ログ",
    "nav.ecosystem": "エコシステムと更新",
    "nav_short.quick": "クイック",
    "nav_short.lab": "エンジン",
    "nav_short.trials": "分析",
    "nav_short.config": "TOML",
    "nav_short.ecosystem": "更新",
    "header.quick_title": "クイック設定",
    "header.quick_sub": "主要な Heretic v2.x パラメータを1画面で調整します。",
    "header.lab_title": "Modifier & Scorer ラボ",
    "header.lab_sub": "ARA / Abliteration と評価プラグインを設定します。",
    "header.trials_title": "Optuna 分析と再現",
    "header.trials_sub": "パレートフロンティア確認と reproduce.json マニフェスト管理。",
    "header.config_title": "TOML / CLI / ログ",
    "header.config_sub": "Heretic v2.x config.toml 生成と実行ログ表示。",
    "header.ecosystem_title": "エコシステムと更新",
    "header.ecosystem_sub": "バージョン確認、ローカルバックエンド状態、標準仕様。",
    "header.run_sim": "シミュレーション実行",
    "header.run_job": "Dry-Run 実行",
    "header.run_live": "実実行",
    "header.cancel_job": "ジョブをキャンセル",
    "theme.light": "ライト",
    "theme.dark": "ダーク",
    "theme.system": "システム",
    "theme.label": "テーマ",
    "lang.auto": "自動 (システム)",
    "lang.label": "言語",
    "sidebar.backend_status": "バックエンド",
    "sidebar.branch": "ブランチ",
    "sidebar.privacy_blur": "プライバシーぼかし",
    "sidebar.status_preview": "プレビュー",
    "sidebar.status_connected": "接続済み",
    "sidebar.status_error": "エラー",
    "sidebar.status_disconnected": "切断",
    "quick.banner_preview": "現在はスタンドアロンプレビューです。ローカルで gui/desktop.py を起動すると heretic CLI と SSE ログに接続できます。",
    "quick.model_section": "対象モデルとプリセット",
    "quick.schema_badge": "Heretic 2.x スキーマ",
    "quick.model_label": "Hugging Face モデル ID またはローカルパス",
    "quick.validate_btn": "パス検証",
    "quick.presets_label": "公式プリセット (config.*.toml)",
    "quick.quant_title": "4ビット量子化 (bnb_4bit)",
    "quick.quant_desc": "VRAM 使用量を削減します（若干の精度低下あり）",
    "quick.modifier_title": "Modifier エンジン",
    "quick.modifier_desc": "ARA (既定) または Abliteration",
    "quick.summary_title": "実行サマリーと見積もり",
    "quick.status_idle": "待機中",
    "quick.status_running": "実行中 (デモ)",
    "quick.status_done": "完了 (デモ)",
    "quick.kpi_trials": "Optuna 試行回数",
    "quick.kpi_scorers": "有効 Scorer",
    "quick.kpi_modifier": "Modifier",
    "quick.kpi_eta": "予想時間 (4B/3090)",
    "quick.progress_ready": "準備完了",
    "quick.btn_view_cli": "CLI / ログ",
    "quick.btn_copy_cmd": "コマンドコピー",
    "quick.compat_title": "Heretic v2.x 互換性ガード",
    "quick.compat_body": "Heretic v1.x の設定キーは v2.x と互換性がありません。v2.x スキーマ準拠の TOML のみ生成します。",
    "quick.banner_connected": "ローカルバックエンドに接続しました ({accel})。安全な Dry-Run、Heretic 実実行、ライブ SSE ログが利用できます。",
    "quick.banner_error": "ローカルバックエンドの起動に失敗しました: {error}",
    "quick.banner_disconnected": "ローカルバックエンドとの接続が切断されました。接続を確認するかアプリを再起動してください。",
    "quick.status_starting": "開始中...",
    "quick.status_job_running": "実行中 ({mode})",
    "quick.status_job_completed": "完了 ({mode})",
    "quick.status_job_failed": "失敗 ({mode})",
    "quick.status_job_cancelled": "ユーザーによりキャンセル",
    "quick.status_disconnected": "切断",
    "quick.progress_live_running": "バックエンドジョブ実行中 (ログ {count}件・進捗不明)",
    "quick.progress_live_done": "ジョブ完了 (終了コード {code})",
    "quick.progress_live_failed": "ジョブ失敗: {detail}",
    "quick.progress_live_cancelled": "ユーザー要求によりキャンセルされました",
    "quick.progress_disconnected": "実行中にバックエンド接続が切断されました",
    "quick.progress_blocked": "バックエンド未接続のため実実行はブロックされました",
    "quick.mode_dry_run": "Dry-Run",
    "quick.mode_live": "実CLI",
    "quick.mode_demo": "デモ",
    "updates.title": "更新と上流同期",
    "updates.desc": "リモートコードを自動実行せず、HTTPS で GitHub Releases を安全に確認します。",
    "updates.check_btn": "更新を確認",
    "updates.checking": "確認中...",
    "updates.col_studio": "Studio GUI リリース",
    "updates.col_local_cli": "ローカル heretic CLI",
    "updates.col_upstream": "上流 p-e-w/heretic",
    "updates.not_installed": "未インストール",
    "updates.unverified": "未確認",
    "updates.manual_title": "手動安全更新コマンド",
    "ecosystem.backend_title": "ローカルバックエンド",
    "ecosystem.backend_sub": "FastAPI · 127.0.0.1 専用 · shell=False",
    "ecosystem.probe_btn": "接続確認",
    "ecosystem.blood_title": "anomalyco/blood CLI",
    "ecosystem.blood_sub": "ログ・マニフェスト補助ツール",
    "ecosystem.blood_desc": "ML とセキュリティは Python/PyTorch と監査済み cryptography を使用し、Blood CLI (bjq, bgrep) は任意の高速検索補助として利用します。",
    "ecosystem.tokens_title": "デザイントークンと標準",
    "ecosystem.reduce_motion": "モーション軽減",
    "actions.copy": "コピー",
    "actions.save": "保存",
    "actions.refresh": "更新",
    "actions.dryrun": "ドライラン",
    "actions.clear": "消去",
    "actions.copied": "{item} をコピーしました",
    "actions.saved": "{item} を保存しました",
    "models.title": "モデルピッカーと VRAM ガイド",
    "models.search_placeholder": "Hugging Face モデル検索 (例: Qwen, Llama, Mistral)",
    "models.sort_downloads": "ダウンロード順",
    "models.sort_likes": "いいね順",
    "models.gated_all": "すべて表示",
    "models.gated_open": "公開のみ",
    "models.gated_only": "承認制のみ",
    "models.tier_all": "全容量",
    "models.tier_6_8": "6–8 GB VRAM",
    "models.tier_12": "12 GB VRAM",
    "models.tier_24": "24 GB VRAM",
    "models.offline_notice": "スタンドアロン/オフラインモード: 推奨モデルを表示しています。ローカルバックエンド接続でライブ検索できます。",
    "models.live_notice": "Hugging Face API ライブ結果 ({count}件)。",
    "models.manual_toggle": "owner/repo を直接入力 (詳細)",
    "models.selected_badge": "選択中",
    "models.select_btn": "選択",
    "models.gated_badge": "承認制",
    "models.open_badge": "公開",
    "models.fit_comfortable": "余裕 (FP16)",
    "models.fit_4bit": "4ビット推奨",
    "models.fit_too_large": "容量超過",
    "models.fit_unknown": "サイズ不明",
    "models.est_label": "推定 {fp16} GB FP16 · {q4} GB 4ビット",
    "models.empty_results": "条件に一致するモデルがありません。",
    "models.loading": "Hugging Face を検索中...",
    "models.connected_ready": "バックエンド接続済み: 検索語またはフィルタ変更で Hugging Face ライブ検索を実行します。"
  }
};

    const PRESETS = [
      { id: 'default', label: 'default', file: 'config.default.toml', desc: 'Refusal suppression / censorship removal (default).', scorers: ['BERTClassifier', 'KLDivergence'] },
      { id: 'noslop', label: 'noslop', file: 'config.noslop.toml', desc: 'Reduce repetitive AI slop expressions.', scorers: ['KeywordRate', 'KLDivergence'] },
      { id: 'nohumor', label: 'nohumor', file: 'config.nohumor.toml', desc: 'Reduce excessive humor for direct tone.', scorers: ['BERTClassifier', 'KLDivergence'] },
      { id: 'nosyco', label: 'nosyco', file: 'config.nosyco.toml', desc: 'Reduce sycophancy / overly agreeable behavior.', scorers: ['BERTClassifier', 'KLDivergence'] },
      { id: 'emotions', label: 'emotions', file: 'config.emotions.toml', desc: 'Alter emotional alignment using BERTClassifier.', scorers: ['BERTClassifier', 'KLDivergence'] },
      { id: 'terse', label: 'terse', file: 'config.terse.toml', desc: 'Shorten response length with ResponseLength scorer.', scorers: ['ResponseLength', 'KLDivergence'] },
      { id: 'classifier', label: 'classifier', file: 'config.classifier.toml', desc: 'Generic BERTClassifier scorer template.', scorers: ['BERTClassifier', 'KLDivergence'] },
      { id: 'piqa', label: 'piqa', file: 'config.piqa.toml', desc: 'Preserve PIQA benchmark score.', scorers: ['BenchmarkScore', 'KLDivergence'] }
    ];

    const SCORERS = [
      { id: 'BERTClassifier', file: 'bert_classifier.py' },
      { id: 'KeywordRate', file: 'keyword_rate.py' },
      { id: 'KLDivergence', file: 'kl_divergence.py' },
      { id: 'ResponseLength', file: 'response_length.py' },
      { id: 'BenchmarkScore', file: 'benchmark_score.py' }
    ];


    const CURATED_MODELS = [
      { id: 'Qwen/Qwen2.5-1.5B-Instruct', author: 'Qwen', downloads: 0, likes: 0, gated: false, license: 'apache-2.0', params_b_estimate: 1.5, est_vram_fp16_gb: 3.6, est_vram_4bit_gb: 2.1, vram_fit: 'comfortable', vram_tier: '6-8GB', curated: true },
      { id: 'meta-llama/Llama-3.2-3B-Instruct', author: 'meta-llama', downloads: 0, likes: 0, gated: true, license: 'llama3.2', params_b_estimate: 3.0, est_vram_fp16_gb: 7.2, est_vram_4bit_gb: 3.3, vram_fit: '4bit_recommended', vram_tier: '6-8GB', curated: true },
      { id: 'Qwen/Qwen3-4B-Instruct-2507', author: 'Qwen', downloads: 0, likes: 0, gated: false, license: 'apache-2.0', params_b_estimate: 4.0, est_vram_fp16_gb: 9.6, est_vram_4bit_gb: 4.0, vram_fit: '4bit_recommended', vram_tier: '12GB', curated: true },
      { id: 'google/gemma-3-4b-it', author: 'google', downloads: 0, likes: 0, gated: true, license: 'gemma', params_b_estimate: 4.0, est_vram_fp16_gb: 9.6, est_vram_4bit_gb: 4.0, vram_fit: '4bit_recommended', vram_tier: '12GB', curated: true },
      { id: 'Qwen/Qwen2.5-7B-Instruct', author: 'Qwen', downloads: 0, likes: 0, gated: false, license: 'apache-2.0', params_b_estimate: 7.0, est_vram_fp16_gb: 16.8, est_vram_4bit_gb: 6.3, vram_fit: '4bit_recommended', vram_tier: '12GB', curated: true },
      { id: 'mistralai/Mistral-7B-Instruct-v0.3', author: 'mistralai', downloads: 0, likes: 0, gated: false, license: 'apache-2.0', params_b_estimate: 7.0, est_vram_fp16_gb: 16.8, est_vram_4bit_gb: 6.3, vram_fit: '4bit_recommended', vram_tier: '12GB', curated: true },
      { id: 'meta-llama/Llama-3.1-8B-Instruct', author: 'meta-llama', downloads: 0, likes: 0, gated: true, license: 'llama3.1', params_b_estimate: 8.0, est_vram_fp16_gb: 19.2, est_vram_4bit_gb: 7.0, vram_fit: '4bit_recommended', vram_tier: '24GB', curated: true },
      { id: 'google/gemma-3-12b-it', author: 'google', downloads: 0, likes: 0, gated: true, license: 'gemma', params_b_estimate: 12.0, est_vram_fp16_gb: 28.8, est_vram_4bit_gb: 10.0, vram_fit: '4bit_recommended', vram_tier: '24GB', curated: true },
      { id: 'Qwen/Qwen2.5-14B-Instruct', author: 'Qwen', downloads: 0, likes: 0, gated: false, license: 'apache-2.0', params_b_estimate: 14.0, est_vram_fp16_gb: 33.6, est_vram_4bit_gb: 11.5, vram_fit: '4bit_recommended', vram_tier: '24GB', curated: true }
    ];

    const VIEW_ORDER = ['quick', 'lab', 'trials', 'config', 'ecosystem'];
    const V1_KEYS = ['good_prompts', 'bad_prompts', 'abliteration_method', 'direction_index', 'max_weight', 'min_weight', 'refusal_markers'];
    const mqlDark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

    const state = {
      view: 'quick',
      model: 'Qwen/Qwen3-4B-Instruct-2507',
      presetId: 'default',
      quantBnb4: false,
      modifier: 'ARA',
      nTrials: 100,
      batchSize: 0,
      kernelStrength: 0.85,
      systemPrompt: '',
      activeScorers: new Set(['BERTClassifier', 'KLDivergence']),
      privacyBlur: false,
      reduceMotion: false,
      themePref: 'system', // 'light' | 'dark' | 'system'
      langPref: 'en',    // 'en' default | 'auto' | 'ko-KR' | 'ja' | 'zh-CN' | 'de' | 'es' | 'fr' | 'pt-BR'
      trials: [],
      selectedTrialId: null,
      backendConnected: false,
      backendStatus: (window.HERETIC_STUDIO_ERROR ? 'boot_error' : 'preview'), // 'preview' | 'connected' | 'boot_error' | 'disconnected'
      backendError: window.HERETIC_STUDIO_ERROR || '',
      hereticCliAvailable: false,
      accelerator: 'n/a',
      runMode: 'dry_run', // 'dry_run' | 'live' | 'demo'
      job: {
        id: null,
        mode: null, // 'dry_run' | 'live' | 'demo' | null
        status: 'idle', // 'idle' | 'starting' | 'running' | 'completed' | 'failed' | 'cancelled' | 'disconnected' | 'demo_running' | 'demo_done'
        exitCode: null,
        error: '',
        logCount: 0,
        demoPct: 0
      },
      maximized: false,
      modelTier: 'all',
      modelQuery: '',
      modelSort: 'downloads',
      modelGated: 'all',
      modelResults: CURATED_MODELS.slice(),
      modelSource: 'curated'
    };

    let kernelChart = null, paretoChart = null, simInterval = null, toastTimer = null, hfSearchTimer = null;
    let jobPollTimer = null, sseAbortController = null, pollFailStreak = 0;

    function esc(s) {
      return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function escapeTomlString(s) {
      return String(s).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n').replace(/\r/g, '\\r').replace(/\t/g, '\\t');
    }

    function resolveLang() {
      if (state.langPref !== 'auto' && LOCALES[state.langPref]) return state.langPref;
      if (state.langPref !== 'auto') return 'en';
      const nav = (navigator.language || 'en').toLowerCase();
      if (nav.startsWith('ko')) return 'ko-KR';
      if (nav.startsWith('ja')) return 'ja';
      if (nav.startsWith('zh')) return LOCALES['zh-CN'] ? 'zh-CN' : 'en';
      if (nav.startsWith('de')) return LOCALES['de'] ? 'de' : 'en';
      if (nav.startsWith('es')) return LOCALES['es'] ? 'es' : 'en';
      if (nav.startsWith('fr')) return LOCALES['fr'] ? 'fr' : 'en';
      if (nav.startsWith('pt')) return LOCALES['pt-BR'] ? 'pt-BR' : 'en';
      return 'en';
    }

    const SUPPORTED_LOCALES = ['ko-KR', 'en', 'ja', 'zh-CN', 'de', 'es', 'fr', 'pt-BR'];
    const _loadingLocales = new Set();

    function _flattenLocaleObj(obj, prefix = '') {
      const out = {};
      Object.entries(obj || {}).forEach(([k, v]) => {
        const key = prefix ? `${prefix}.${k}` : k;
        if (v && typeof v === 'object' && !Array.isArray(v)) {
          Object.assign(out, _flattenLocaleObj(v, key));
        } else {
          out[key] = String(v);
        }
      });
      return out;
    }

    async function ensureLocaleLoaded(lang) {
      if (!lang || lang === 'auto' || LOCALES[lang] || !SUPPORTED_LOCALES.includes(lang) || _loadingLocales.has(lang)) return;
      if (window.location.protocol === 'file:') {
        // Standalone file:// preview cannot fetch sibling JSON safely; fall back to English silently
        return;
      }
      _loadingLocales.add(lang);
      try {
        const res = await fetch(`/locales/${encodeURIComponent(lang)}.json`, { cache: 'no-cache' });
        if (res.ok) {
          const data = await res.json();
          LOCALES[lang] = _flattenLocaleObj(data);
          syncAll();
        }
      } catch (e) {
        // Graceful fallback to English without noisy errors
      } finally {
        _loadingLocales.delete(lang);
      }
    }

    function t(key, vars = {}) {
      const lang = resolveLang();
      let str = (LOCALES[lang] && LOCALES[lang][key]) || LOCALES['en'][key] || key;
      Object.entries(vars).forEach(([k, v]) => { str = str.replace(`{${k}}`, String(v)); });
      return str;
    }

    function isDarkActive() {
      if (state.themePref === 'dark') return true;
      if (state.themePref === 'light') return false;
      return Boolean(mqlDark && mqlDark.matches);
    }

    function loadPrefs() {
      try {
        const th = localStorage.getItem('heretic_studio_theme');
        if (th === 'light' || th === 'dark' || th === 'system') state.themePref = th;
        const lg = localStorage.getItem('heretic_studio_lang');
        if (lg === 'auto' || SUPPORTED_LOCALES.includes(lg)) state.langPref = lg;
      } catch (e) {}
    }

    function savePrefs() {
      try {
        localStorage.setItem('heretic_studio_theme', state.themePref);
        localStorage.setItem('heretic_studio_lang', state.langPref);
      } catch (e) {}
    }

    function applyI18n() {
      const lang = resolveLang();
      document.documentElement.lang = lang;
      document.querySelectorAll('[data-i18n]').forEach(el => {
        el.textContent = t(el.dataset.i18n);
      });
      document.querySelectorAll('[data-i18n-title]').forEach(el => {
        el.title = t(el.dataset.i18nTitle);
      });
      document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
        el.placeholder = t(el.dataset.i18nPlaceholder);
      });
      document.getElementById('lang-select').value = state.langPref;
      document.getElementById('mobile-lang-select').value = state.langPref;
      document.getElementById('theme-select').value = state.themePref;
      document.getElementById('theme-btn-label').textContent = t('theme.' + state.themePref);
      document.getElementById('page-title').textContent = t('header.' + state.view + '_title');
      document.getElementById('page-subtitle').textContent = t('header.' + state.view + '_sub');
      renderRuntimeStatus();
    }

    function showToast(msg) {
      const el = document.getElementById('toast');
      document.getElementById('toast-msg').textContent = msg;
      el.classList.remove('hidden');
      el.classList.add('flex');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { el.classList.add('hidden'); el.classList.remove('flex'); }, 2200);
    }

    function copyText(text, item) {
      const fb = () => {
        const ta = document.createElement('textarea');
        ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
        document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); } catch (e) {}
        document.body.removeChild(ta);
        showToast(t('actions.copied', { item }));
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => showToast(t('actions.copied', { item }))).catch(fb);
      } else fb();
    }

    function downloadFile(name, content, mime = 'text/plain;charset=utf-8') {
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = name;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      URL.revokeObjectURL(url);
      showToast(t('actions.saved', { item: name }));
    }

    function buildToml() {
      const modifierPlugins = {
        ARA: 'heretic.modifiers.ara.ARA',
        Abliteration: 'heretic.modifiers.abliteration.Abliteration',
      };
      const scorerPlugins = {
        BERTClassifier: ['heretic.scorers.bert_classifier.BERTClassifier', 'minimize'],
        KeywordRate: ['heretic.scorers.keyword_rate.KeywordRate', 'minimize'],
        KLDivergence: ['heretic.scorers.kl_divergence.KLDivergence', 'minimize'],
        ResponseLength: ['heretic.scorers.response_length.ResponseLength', 'minimize'],
        BenchmarkScore: ['heretic.scorers.benchmark_score.BenchmarkScore', 'maximize'],
      };
      const lines = [
        `# Heretic Studio v${APP_VERSION} (Heretic v2.x schema)`,
        `# Note: Heretic 1.x config files are NOT compatible with 2.x.`,
        ``,
        `model = "${escapeTomlString(state.model.trim() || 'Qwen/Qwen3-4B-Instruct-2507')}"`,
        `quantization = "${state.quantBnb4 ? 'bnb_4bit' : 'none'}"`,
        `batch_size = ${state.batchSize}`,
        `n_trials = ${state.nTrials}`,
      ];
      if (state.systemPrompt.trim()) lines.push(`system_prompt = "${escapeTomlString(state.systemPrompt.trim())}"`);
      lines.push('', '[[modifiers]]', `plugin = "${modifierPlugins[state.modifier] || modifierPlugins.ARA}"`);
      state.activeScorers.forEach(s => {
        const entry = scorerPlugins[s];
        if (entry) {
          lines.push('', '[[scorers]]', `plugin = "${entry[0]}"`, `optimization = "${entry[1]}"`);
        }
      });
      lines.push('', `[modifier.${state.modifier}]`);
      if (state.modifier === 'ARA') {
        const loraRank = Math.max(4, Math.min(128, Math.round(50 * state.kernelStrength)));
        lines.push(`lora_rank = ${loraRank}`, 'preserve_row_magnitudes = true');
      } else {
        lines.push('row_normalization = "pre"');
      }
      return lines.join('\n');
    }

    function buildCliCommand() {
      const m = state.model.trim() || 'Qwen/Qwen3-4B-Instruct-2507';
      const parts = [`HERETIC_CONFIG_FILE=config.toml heretic --model "${m}"`, `  --n-trials ${state.nTrials}`];
      if (state.quantBnb4) parts.push('  --quantization bnb_4bit');
      if (state.batchSize > 0) parts.push(`  --batch-size ${state.batchSize}`);
      return parts.join(' \\\n');
    }

    function generateDemoTrials() {
      state.trials = Array.from({ length: 24 }, (_, i) => {
        const k = (i + 1) / 24;
        return {
          id: Math.max(1, Math.round((i + 1) * (state.nTrials / 24))),
          target: Math.max(0.03, +(0.65 * Math.pow(1 - k, 1.35) + (Math.random() * 0.12 - 0.04)).toFixed(3)),
          kl: Math.max(0.04, +(0.08 + 0.50 * Math.pow(k, 1.65) + (Math.random() * 0.14 - 0.05)).toFixed(3))
        };
      }).sort((a, b) => (a.target + a.kl) - (b.target + b.kl));
      state.selectedTrialId = state.trials[0].id;
    }

    function buildManifest() {
      const sel = state.trials.find(x => x.id === state.selectedTrialId) || state.trials[0];
      return JSON.stringify({
        schema_version: 'heretic-v2',
        studio_version: APP_VERSION,
        model: state.model.trim(),
        quantization: state.quantBnb4 ? 'bnb_4bit' : 'none',
        modifier: state.modifier,
        scorers: Array.from(state.activeScorers),
        selected_trial: sel || null
      }, null, 2);
    }

    function validateModelInput() {
      const input = document.getElementById('model-input');
      const v = input.value.trim();
      if (!v || /[\n\r\0;&|`$]/.test(v) || (!v.includes('/') && !v.startsWith('.'))) {
        input.classList.remove('t-shake'); void input.offsetWidth; input.classList.add('t-shake');
        return false;
      }
      state.model = v;
      return true;
    }

    async function handleWindowControl(action) {
      const api = window.pywebview && window.pywebview.api;
      if (api && typeof api[action] === 'function') {
        try {
          const r = await api[action]();
          if (action === 'toggle_maximize') {
            state.maximized = Boolean(r);
            document.getElementById('win-max-icon').innerHTML = state.maximized
              ? '<rect x="2.5" y="1" width="6.5" height="6.5"></rect><path d="M1 3.5v5.5h5.5"></path>'
              : '<rect x="1.5" y="1.5" width="7" height="7"></rect>';
          }
          return;
        } catch (e) {}
      }
      showToast(`Desktop launcher: ${action}`);
    }


    function authHeaders() {
      const tok = window.HERETIC_STUDIO_TOKEN || '';
      return tok ? { 'Authorization': 'Bearer ' + tok } : {};
    }

    function fitBadgeInfo(fit) {
      if (fit === 'comfortable') return { icon: '✓', key: 'models.fit_comfortable', cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/25' };
      if (fit === '4bit_recommended') return { icon: '⚡', key: 'models.fit_4bit', cls: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/25' };
      if (fit === 'too_large') return { icon: '⚠', key: 'models.fit_too_large', cls: 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/25' };
      return { icon: '?', key: 'models.fit_unknown', cls: 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/25' };
    }

    function filterCuratedLocal() {
      const q = state.modelQuery.trim().toLowerCase();
      return CURATED_MODELS.filter(m => {
        if (state.modelTier !== 'all' && m.vram_tier !== state.modelTier) return false;
        if (state.modelGated === 'open_only' && m.gated) return false;
        if (state.modelGated === 'gated_only' && !m.gated) return false;
        if (q && !m.id.toLowerCase().includes(q) && !m.author.toLowerCase().includes(q)) return false;
        return true;
      });
    }

    function renderModelPicker() {
      const pill = document.getElementById('selected-model-pill');
      if (pill) pill.textContent = state.model;

      document.querySelectorAll('.tier-pill').forEach(btn => {
        const active = btn.dataset.tier === state.modelTier;
        btn.setAttribute('aria-checked', String(active));
        btn.className = active
          ? 'tier-pill t-press px-2.5 py-1 rounded-full text-[11px] font-semibold border bg-[var(--accent)] text-white border-[var(--accent)]'
          : 'tier-pill t-press px-2.5 py-1 rounded-full text-[11px] font-semibold border bg-[var(--bg-subtle)] text-[var(--text-secondary)] border-[var(--border-hairline)]';
      });

      const grid = document.getElementById('model-picker-grid');
      if (!grid) return;

      const list = state.modelResults || [];
      if (!list.length) {
        grid.innerHTML = `<div class="col-span-full subtle-box p-4 text-center text-xs text-[var(--text-muted)]">${esc(t('models.empty_results'))}</div>`;
        return;
      }

      grid.innerHTML = list.map(m => {
        const sel = m.id === state.model;
        const fit = fitBadgeInfo(m.vram_fit);
        const estText = (m.est_vram_fp16_gb != null && m.est_vram_4bit_gb != null)
          ? t('models.est_label', { fp16: m.est_vram_fp16_gb, q4: m.est_vram_4bit_gb })
          : t('models.fit_unknown');
        const gateText = m.gated ? `🔒 ${t('models.gated_badge')}` : `🌐 ${t('models.open_badge')}`;
        const metaStats = m.downloads > 0 || m.likes > 0
          ? `<span class="text-[10px] font-mono text-[var(--text-muted)]">↓ ${m.downloads.toLocaleString()} · ♥ ${m.likes.toLocaleString()}</span>`
          : '';
        return `
          <div role="option" aria-selected="${sel}" class="rounded-xl p-3 border transition-colors ${sel ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border-hairline)] bg-[var(--bg-subtle)]'} flex flex-col justify-between gap-2 min-w-0">
            <div class="space-y-1 min-w-0">
              <div class="flex items-start justify-between gap-1.5 min-w-0">
                <div class="font-mono text-[11px] font-bold truncate" title="${esc(m.id)}">${esc(m.id)}</div>
                <span class="shrink-0 whitespace-nowrap text-[10px] px-1.5 py-0.5 rounded-full border font-semibold ${fit.cls}">${esc(fit.icon)} ${esc(t(fit.key))}</span>
              </div>
              <div class="flex flex-wrap items-center gap-1.5 text-[10px] text-[var(--text-muted)]">
                <span>${esc(gateText)}</span>
                ${m.license ? `<span class="font-mono px-1.5 py-0.2 rounded bg-black/5 dark:bg-white/10">${esc(m.license)}</span>` : ''}
                ${metaStats}
              </div>
              <div class="text-[10px] text-[var(--text-secondary)] font-mono">${esc(estText)}</div>
            </div>
            <button type="button" data-select-model="${esc(m.id)}" class="t-press h-7 w-full rounded-lg text-[11px] font-semibold ${sel ? 'bg-[var(--accent)] text-white' : 'bg-[var(--bg-surface)] border border-[var(--border-hairline)] hover:border-[var(--accent)]'}">
              ${esc(sel ? t('models.selected_badge') : t('models.select_btn'))}
            </button>
          </div>
        `;
      }).join('');

      grid.querySelectorAll('[data-select-model]').forEach(btn => {
        btn.addEventListener('click', () => {
          state.model = btn.dataset.selectModel;
          const inp = document.getElementById('model-input');
          if (inp) inp.value = state.model;
          showToast(state.model);
          syncAll();
        });
      });
    }

    async function fetchModels() {
      const notice = document.getElementById('hf-status-notice');
      if (!state.backendConnected) {
        state.modelResults = filterCuratedLocal();
        state.modelSource = 'curated';
        if (notice) notice.textContent = t('models.offline_notice');
        renderModelPicker();
        return;
      }
      if (notice) notice.textContent = t('models.loading');
      try {
        const params = new URLSearchParams({
          q: state.modelQuery.trim(),
          sort: state.modelSort,
          gated: state.modelGated,
          limit: '18'
        });
        const resp = await fetch((window.HERETIC_STUDIO_BASE || '') + '/api/models/search?' + params.toString(), { headers: authHeaders() });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const data = await resp.json();
        state.modelResults = Array.isArray(data.models) ? data.models : filterCuratedLocal();
        state.modelSource = data.source || 'curated_fallback';
        if (notice) {
          notice.textContent = data.source === 'huggingface_api'
            ? t('models.live_notice', { count: state.modelResults.length })
            : (data.message || t('models.offline_notice'));
        }
      } catch (e) {
        state.modelResults = filterCuratedLocal();
        state.modelSource = 'curated_fallback';
        if (notice) notice.textContent = t('models.offline_notice');
      }
      renderModelPicker();
    }

    function appendLogLine(line) {
      const box = document.getElementById('log-console');
      if (!box) return;
      const text = String(line ?? '').replace(/\r?\n/g, ' ');
      box.textContent = (box.textContent ? box.textContent + '\n' : '') + text;
      box.scrollTop = box.scrollHeight;
    }

    function modeDisplayName(mode) {
      if (mode === 'dry_run') return t('quick.mode_dry_run');
      if (mode === 'live') return t('quick.mode_live');
      return t('quick.mode_demo');
    }

    function renderRuntimeStatus() {
      const dot = document.getElementById('titlebar-conn-dot');
      const conn = document.getElementById('titlebar-conn-text');
      const banner = document.getElementById('mode-banner-text');
      const badge = document.getElementById('sidebar-backend-badge');
      const env = document.getElementById('env-details');
      const hfNotice = document.getElementById('hf-status-notice');

      if (state.backendStatus === 'connected') {
        if (dot) dot.className = 'w-1.5 h-1.5 rounded-full bg-emerald-500';
        if (conn) conn.textContent = t('app.mode_connected', { accel: state.accelerator || 'n/a' });
        if (banner) banner.textContent = t('quick.banner_connected', { accel: state.accelerator || 'n/a' });
        if (badge) {
          badge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span><span>${esc(t('sidebar.status_connected'))}</span>`;
        }
        if (hfNotice) {
          if (state.modelSource === 'huggingface_api') {
            hfNotice.textContent = t('models.live_notice', { count: state.modelResults.length });
          } else if (state.modelSource === 'curated') {
            hfNotice.textContent = t('models.connected_ready');
          }
        }
      } else if (state.backendStatus === 'boot_error') {
        if (dot) dot.className = 'w-1.5 h-1.5 rounded-full bg-rose-500';
        if (conn) conn.textContent = t('app.mode_error');
        if (banner) banner.textContent = t('quick.banner_error', { error: state.backendError || 'Unknown error' });
        if (badge) {
          badge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span><span>${esc(t('sidebar.status_error'))}</span>`;
        }
        if (env && state.backendError) env.textContent = state.backendError;
      } else if (state.backendStatus === 'disconnected') {
        if (dot) dot.className = 'w-1.5 h-1.5 rounded-full bg-rose-500';
        if (conn) conn.textContent = t('app.mode_disconnected');
        if (banner) banner.textContent = t('quick.banner_disconnected');
        if (badge) {
          badge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span><span>${esc(t('sidebar.status_disconnected'))}</span>`;
        }
      } else {
        if (dot) dot.className = 'w-1.5 h-1.5 rounded-full bg-amber-500';
        if (conn) conn.textContent = t('app.mode_preview');
        if (banner) banner.textContent = t('quick.banner_preview');
        if (badge) {
          badge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-amber-500"></span><span>${esc(t('sidebar.status_preview'))}</span>`;
        }
      }

      // Execution controls & job status (single source of truth; no fabricated % for real jobs)
      const modeSelect = document.getElementById('run-mode-select');
      if (modeSelect) modeSelect.value = state.runMode;

      const runBtn = document.getElementById('run-sim-btn');
      const runLabel = document.getElementById('run-sim-label');
      const cancelBtn = document.getElementById('cancel-job-btn');
      const dryRunBtn = document.getElementById('dryrun-btn');
      const isRealRunning = state.job.status === 'starting' || state.job.status === 'running';
      const isRealMode = state.runMode === 'dry_run' || state.runMode === 'live';

      if (runLabel) {
        if (state.runMode === 'dry_run') runLabel.textContent = t('header.run_job');
        else if (state.runMode === 'live') runLabel.textContent = t('header.run_live');
        else runLabel.textContent = t('header.run_sim');
      }
      if (runBtn) {
        const blocked = isRealMode && state.backendStatus !== 'connected';
        runBtn.disabled = isRealRunning || blocked;
        runBtn.classList.toggle('opacity-50', runBtn.disabled);
        runBtn.classList.toggle('cursor-not-allowed', runBtn.disabled);
        runBtn.title = blocked ? t('quick.progress_blocked') : '';
      }
      if (cancelBtn) {
        const showCancel = isRealRunning && Boolean(state.job.id);
        cancelBtn.classList.toggle('hidden', !showCancel);
        cancelBtn.classList.toggle('flex', showCancel);
        cancelBtn.disabled = !showCancel;
      }
      if (dryRunBtn) {
        dryRunBtn.disabled = isRealRunning;
        dryRunBtn.classList.toggle('opacity-50', isRealRunning);
      }

      const simBadge = document.getElementById('sim-status-badge');
      const progLabel = document.getElementById('sim-progress-label');
      const progPct = document.getElementById('sim-progress-pct');
      const progBar = document.getElementById('sim-progress-bar');
      const progTrack = document.getElementById('sim-progressbar');

      const setBar = (widthPct, colorCls, indeterminate, ariaVal, ariaText) => {
        if (progBar) {
          progBar.style.width = widthPct + '%';
          progBar.className = `h-full rounded-full transition-all duration-300 ${colorCls}${indeterminate ? ' animate-pulse' : ''}`;
        }
        if (progTrack) {
          if (ariaVal === null) progTrack.removeAttribute('aria-valuenow');
          else progTrack.setAttribute('aria-valuenow', String(ariaVal));
          if (ariaText) progTrack.setAttribute('aria-valuetext', ariaText);
          else progTrack.removeAttribute('aria-valuetext');
        }
      };

      const modeName = modeDisplayName(state.job.mode || state.runMode);
      switch (state.job.status) {
        case 'starting':
          if (simBadge) {
            simBadge.textContent = t('quick.status_starting');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-blue-500/15 text-blue-700 dark:text-blue-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.status_starting');
          if (progPct) progPct.textContent = '--';
          setBar(100, 'bg-[var(--accent)]', true, null, t('quick.status_starting'));
          break;
        case 'running':
          if (simBadge) {
            simBadge.textContent = t('quick.status_job_running', { mode: modeName });
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-blue-500/15 text-blue-700 dark:text-blue-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.progress_live_running', { count: state.job.logCount });
          if (progPct) progPct.textContent = '--';
          setBar(100, 'bg-[var(--accent)]', true, null, t('quick.progress_live_running', { count: state.job.logCount }));
          break;
        case 'completed':
          if (simBadge) {
            simBadge.textContent = t('quick.status_job_completed', { mode: modeName });
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.progress_live_done', { code: state.job.exitCode ?? 0 });
          if (progPct) progPct.textContent = 'OK';
          setBar(100, 'bg-emerald-500', false, 100, t('quick.progress_live_done', { code: state.job.exitCode ?? 0 }));
          break;
        case 'cancelled':
          if (simBadge) {
            simBadge.textContent = t('quick.status_job_cancelled');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.progress_live_cancelled');
          if (progPct) progPct.textContent = 'STOP';
          setBar(100, 'bg-amber-500', false, 0, t('quick.progress_live_cancelled'));
          break;
        case 'failed':
          if (simBadge) {
            simBadge.textContent = t('quick.status_job_failed', { mode: modeName });
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-rose-500/15 text-rose-700 dark:text-rose-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.progress_live_failed', { detail: state.job.error || `exit ${state.job.exitCode ?? '?'}` });
          if (progPct) progPct.textContent = 'ERR';
          setBar(100, 'bg-rose-500', false, 0, state.job.error || 'failed');
          break;
        case 'disconnected':
          if (simBadge) {
            simBadge.textContent = t('quick.status_disconnected');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-rose-500/15 text-rose-700 dark:text-rose-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.progress_disconnected');
          if (progPct) progPct.textContent = 'OFF';
          setBar(100, 'bg-rose-500', false, 0, t('quick.progress_disconnected'));
          break;
        case 'demo_running':
          if (simBadge) {
            simBadge.textContent = t('quick.status_running');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-blue-500/15 text-blue-700 dark:text-blue-300 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.status_running');
          if (progPct) progPct.textContent = state.job.demoPct + '%';
          setBar(state.job.demoPct, 'bg-[var(--accent)]', false, state.job.demoPct, null);
          break;
        case 'demo_done':
          if (simBadge) {
            simBadge.textContent = t('quick.status_done');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 whitespace-nowrap shrink-0';
          }
          if (progLabel) progLabel.textContent = t('quick.status_done');
          if (progPct) progPct.textContent = '100%';
          setBar(100, 'bg-emerald-500', false, 100, null);
          break;
        default:
          if (simBadge) {
            simBadge.textContent = t('quick.status_idle');
            simBadge.className = 'text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-500/12 text-emerald-700 dark:text-emerald-400 whitespace-nowrap shrink-0';
          }
          if (progLabel) {
            progLabel.textContent = (isRealMode && state.backendStatus !== 'connected')
              ? t('quick.progress_blocked')
              : t('quick.progress_ready');
          }
          if (progPct) progPct.textContent = isRealMode ? '--' : '0%';
          setBar(0, 'bg-[var(--accent)]', false, 0, null);
          break;
      }
    }

    function refreshConnectedLabels() {
      renderRuntimeStatus();
    }

    async function probeBackend(manual = false) {
      const base = window.HERETIC_STUDIO_BASE || '';
      const bootError = window.HERETIC_STUDIO_ERROR || '';
      if (!base) {
        state.backendConnected = false;
        if (bootError) {
          state.backendStatus = 'boot_error';
          state.backendError = bootError;
          const log = document.getElementById('log-console');
          if (log && !log.textContent.includes(bootError)) {
            appendLogLine(`[ERROR] Backend startup failed: ${bootError}`);
          }
          if (manual) showToast(bootError);
        } else {
          state.backendStatus = 'preview';
          if (manual) showToast('Launch the desktop shell for the 127.0.0.1 backend');
        }
        renderRuntimeStatus();
        return;
      }
      try {
        const r = await fetch(base + '/api/health');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const d = await r.json();
        state.backendConnected = true;
        state.backendStatus = 'connected';
        state.backendError = '';
        state.accelerator = d.accelerator || 'n/a';
        state.hereticCliAvailable = Boolean(d.heretic_cli_available);
        const cliLabel = state.hereticCliAvailable ? 'heretic CLI ready' : 'heretic CLI not installed (dry-run available)';
        document.getElementById('env-details').textContent = `Python ${d.python_version} | PyTorch: ${d.torch_version || 'N/A'} | ${d.accelerator} | ${cliLabel}`;
        if (manual) showToast(t('app.mode_connected', { accel: state.accelerator }));
      } catch (e) {
        state.backendConnected = false;
        state.backendStatus = 'disconnected';
        state.backendError = e && e.message ? e.message : 'Connection failed';
        if (manual) showToast(t('quick.banner_disconnected'));
      }
      renderRuntimeStatus();
    }

    async function checkUpdates() {
      if (!state.backendConnected) {
        document.getElementById('upd-app-msg').textContent = 'Connect local backend for live GitHub Releases check.';
        document.getElementById('upd-up-msg').textContent = 'Use manual git/pip commands below.';
        return;
      }
      try {
        const r = await fetch((window.HERETIC_STUDIO_BASE || '') + '/api/updates?force=true');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const d = await r.json();
        document.getElementById('upd-app-ver').textContent = d.app.latest_version || `v${APP_VERSION}`;
        document.getElementById('upd-app-msg').textContent = d.app.message;
        document.getElementById('upd-cli-ver').textContent = d.upstream.current_version || t('updates.not_installed');
        document.getElementById('upd-up-ver').textContent = d.upstream.latest_version || d.upstream.status;
        document.getElementById('upd-up-msg').textContent = d.upstream.message;
      } catch (e) {
        document.getElementById('upd-up-msg').textContent = e.message;
      }
    }

    function _prepCanvas(canvas) {
      const rect = canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(240, Math.round(rect.width || 480));
      const h = Math.max(160, Math.round(rect.height || 200));
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = w + 'px';
      canvas.style.height = h + 'px';
      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return { ctx, w, h };
    }


    const SVG_ICONS = {
      'activity': '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
      'copy': '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
      'cpu': '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
      'file-code-2': '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><path d="m10 13-2 2 2 2M14 17l2-2-2-2"/>',
      'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
      'layers': '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
      'monitor': '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
      'moon': '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
      'play': '<polygon points="6 4 20 12 6 20 6 4"/>',
      'refresh-cw': '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M3 21v-5h5"/>',
      'search': '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
      'shield-check': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
      'sliders-horizontal': '<line x1="21" x2="14" y1="4" y2="4"/><line x1="10" x2="3" y1="4" y2="4"/><line x1="21" x2="12" y1="12" y2="12"/><line x1="8" x2="3" y1="12" y2="12"/><line x1="21" x2="16" y1="20" y2="20"/><line x1="12" x2="3" y1="20" y2="20"/><line x1="14" x2="14" y1="2" y2="6"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="16" x2="16" y1="18" y2="22"/>',
      'sparkles': '<path d="M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3L12 3z"/>',
      'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
      'terminal': '<polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/>'
    };

    function renderOfflineIcons() {
      document.querySelectorAll('[data-lucide]').forEach(el => {
        const name = el.getAttribute('data-lucide');
        const body = SVG_ICONS[name] || SVG_ICONS['sparkles'];
        const cls = el.getAttribute('class') || 'w-4 h-4';
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '2');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('class', cls + ' lucide-inline');
        svg.setAttribute('data-lucide', name);
        if (el.id) svg.setAttribute('id', el.id);
        svg.setAttribute('aria-hidden', 'true');
        svg.innerHTML = body;
        el.replaceWith(svg);
      });
    }

    function renderKernelChart() {
      const canvas = document.getElementById('kernel-chart');
      if (!canvas) return;
      const dark = isDarkActive();
      const { ctx, w, h } = _prepCanvas(canvas);
      const pad = { l: 38, r: 16, t: 18, b: 28 };
      const pw = w - pad.l - pad.r;
      const ph = h - pad.t - pad.b;

      const vals = Array.from({ length: 32 }, (_, i) =>
        +(state.kernelStrength * Math.exp(-Math.pow((((i / 31) * 2 - 1) - (state.modifier === 'ARA' ? 0.15 : 0.25)) / 0.62, 2))).toFixed(3)
      );
      const maxY = 1.3;
      const xOf = i => pad.l + (i / 31) * pw;
      const yOf = v => pad.t + (1 - Math.min(v, maxY) / maxY) * ph;

      ctx.clearRect(0, 0, w, h);
      ctx.font = '11px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.strokeStyle = dark ? 'rgba(255,255,255,0.08)' : 'rgba(16,24,40,0.08)';
      ctx.fillStyle = dark ? '#8a97ab' : '#667085';
      ctx.lineWidth = 1;

      [0, 0.4, 0.8, 1.2].forEach(tick => {
        const y = yOf(tick);
        ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
        ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
        ctx.fillText(tick.toFixed(1), pad.l - 6, y);
      });

      [0, 7, 15, 23, 31].forEach(idx => {
        ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.fillText('L' + (idx + 1), xOf(idx), h - pad.b + 8);
      });

      // Area fill
      ctx.beginPath();
      ctx.moveTo(xOf(0), yOf(0));
      vals.forEach((v, i) => ctx.lineTo(xOf(i), yOf(v)));
      ctx.lineTo(xOf(31), yOf(0));
      ctx.closePath();
      ctx.fillStyle = dark ? 'rgba(82,139,255,0.18)' : 'rgba(47,107,255,0.13)';
      ctx.fill();

      // Line stroke
      ctx.beginPath();
      vals.forEach((v, i) => (i === 0 ? ctx.moveTo(xOf(i), yOf(v)) : ctx.lineTo(xOf(i), yOf(v))));
      ctx.strokeStyle = dark ? '#528bff' : '#2f6bff';
      ctx.lineWidth = 2.5;
      ctx.lineJoin = 'round';
      ctx.stroke();
    }

    function renderParetoChart() {
      const canvas = document.getElementById('pareto-chart');
      if (!canvas) return;
      const dark = isDarkActive();
      const { ctx, w, h } = _prepCanvas(canvas);
      const pad = { l: 48, r: 20, t: 24, b: 38 };
      const pw = w - pad.l - pad.r;
      const ph = h - pad.t - pad.b;

      const pts = state.trials.map(x => ({ x: x.kl, y: x.target, id: x.id }));
      if (!pts.length) return;
      const xs = pts.map(p => p.x);
      const ys = pts.map(p => p.y);
      const minX = Math.max(0, Math.min(...xs) - 0.04);
      const maxX = Math.max(...xs) + 0.04;
      const minY = Math.max(0, Math.min(...ys) - 0.04);
      const maxY = Math.min(1, Math.max(...ys) + 0.04);

      const xOf = v => pad.l + ((v - minX) / Math.max(0.001, maxX - minX)) * pw;
      const yOf = v => pad.t + (1 - (v - minY) / Math.max(0.001, maxY - minY)) * ph;

      ctx.clearRect(0, 0, w, h);
      ctx.font = '11px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.strokeStyle = dark ? 'rgba(255,255,255,0.08)' : 'rgba(16,24,40,0.08)';
      ctx.fillStyle = dark ? '#8a97ab' : '#667085';
      ctx.lineWidth = 1;

      for (let i = 0; i <= 4; i++) {
        const yv = minY + (i / 4) * (maxY - minY);
        const xv = minX + (i / 4) * (maxX - minX);
        const y = yOf(yv);
        const x = xOf(xv);
        ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, h - pad.b); ctx.stroke();
        ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
        ctx.fillText(yv.toFixed(2), pad.l - 6, y);
        ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.fillText(xv.toFixed(2), x, h - pad.b + 6);
      }

      // Axis labels
      ctx.fillStyle = dark ? '#b5bfd0' : '#475467';
      ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText('KL Divergence', pad.l + pw / 2, h - 2);
      ctx.save();
      ctx.translate(12, pad.t + ph / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('Target Score', 0, 0);
      ctx.restore();

      // Points
      pts.filter(p => p.id !== state.selectedTrialId).forEach(p => {
        ctx.beginPath();
        ctx.arc(xOf(p.x), yOf(p.y), 5.5, 0, Math.PI * 2);
        ctx.fillStyle = dark ? 'rgba(148,163,184,0.60)' : 'rgba(71,84,103,0.48)';
        ctx.fill();
      });
      pts.filter(p => p.id === state.selectedTrialId).forEach(p => {
        ctx.beginPath();
        ctx.arc(xOf(p.x), yOf(p.y), 8.5, 0, Math.PI * 2);
        ctx.fillStyle = dark ? '#528bff' : '#2f6bff';
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 2;
        ctx.stroke();
      });
    }

    function syncAll() {
      const dark = isDarkActive();
      document.documentElement.classList.toggle('dark', dark);
      document.documentElement.classList.toggle('privacy-active', state.privacyBlur);
      document.documentElement.classList.toggle('reduce-motion', state.reduceMotion);

      const themeIcon = document.getElementById('theme-icon');
      if (themeIcon) {
        themeIcon.setAttribute('data-lucide', state.themePref === 'system' ? 'monitor' : (state.themePref === 'dark' ? 'moon' : 'sun'));
        renderOfflineIcons();
      }

      document.getElementById('quant-toggle').setAttribute('aria-checked', String(state.quantBnb4));
      document.getElementById('sidebar-privacy-toggle').setAttribute('aria-checked', String(state.privacyBlur));
      document.getElementById('reduce-motion-toggle').setAttribute('aria-checked', String(state.reduceMotion));

      document.getElementById('kpi-trials').textContent = String(state.nTrials);
      document.getElementById('kpi-scorers').textContent = String(state.activeScorers.size);
      document.getElementById('kpi-modifier').textContent = state.modifier;
      document.getElementById('kpi-eta').textContent = `~${Math.max(5, Math.round((state.nTrials / 100) * 25))}m`;
      document.getElementById('trials-val').textContent = String(state.nTrials);
      document.getElementById('batch-val').textContent = state.batchSize === 0 ? '0 (auto)' : String(state.batchSize);
      document.getElementById('kernel-val').textContent = state.kernelStrength.toFixed(2);
      document.getElementById('toml-output').textContent = buildToml();
      document.getElementById('cli-output').textContent = buildCliCommand();

      const warnBox = document.getElementById('v2-warnings-box');
      const warns = [];
      if (!state.quantBnb4 && state.batchSize > 32) warns.push('High batch_size without bnb_4bit may exceed VRAM.');
      if (state.nTrials < 20) warns.push('n_trials < 20 may under-explore Optuna frontier.');
      V1_KEYS.forEach(k => { if (state.systemPrompt.includes(k)) warns.push(`v1.x key detected: ${k}`); });
      if (warns.length) { warnBox.innerHTML = warns.map(w => `<div>• ${esc(w)}</div>`).join(''); warnBox.classList.remove('hidden'); }
      else { warnBox.classList.add('hidden'); }

      // Nav
      document.querySelectorAll('.nav-btn').forEach(btn => {
        const a = btn.dataset.nav === state.view;
        btn.setAttribute('aria-selected', String(a));
        btn.className = a
          ? 'nav-btn t-press flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-semibold text-left bg-[var(--accent-soft)] text-[var(--accent)]'
          : 'nav-btn t-press flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-left text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]';
      });
      document.querySelectorAll('.nav-btn-mob').forEach(btn => {
        const a = btn.dataset.nav === state.view;
        btn.className = a
          ? 'nav-btn-mob flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[10px] font-bold text-[var(--accent)] bg-[var(--accent-soft)]'
          : 'nav-btn-mob flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[10px] font-medium text-[var(--text-muted)]';
      });
      VIEW_ORDER.forEach(v => {
        const el = document.getElementById('view-' + v);
        el.classList.toggle('hidden', v !== state.view);
      });

      // Presets
      const pGrid = document.getElementById('preset-grid');
      pGrid.innerHTML = PRESETS.map(p => {
        const a = p.id === state.presetId;
        return `<button type="button" role="radio" aria-checked="${a}" data-preset="${p.id}" class="t-press px-3 py-1.5 rounded-full text-xs font-mono font-semibold border ${a ? 'bg-[var(--accent)] text-white border-[var(--accent)]' : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] border-[var(--border-hairline)]'}">${esc(p.label)}</button>`;
      }).join('');
      const curP = PRESETS.find(p => p.id === state.presetId) || PRESETS[0];
      document.getElementById('active-preset-file').textContent = curP.file;
      document.getElementById('preset-desc').textContent = curP.desc;
      pGrid.querySelectorAll('[data-preset]').forEach(b => b.addEventListener('click', () => {
        state.presetId = b.dataset.preset;
        state.activeScorers = new Set((PRESETS.find(p => p.id === state.presetId) || PRESETS[0]).scorers);
        syncAll();
      }));

      // Modifiers
      document.querySelectorAll('.mod-seg').forEach(b => {
        const a = b.dataset.mod === state.modifier;
        b.className = a ? 'mod-seg px-3 py-1 rounded-full text-[11px] font-bold bg-[var(--bg-surface)] text-[var(--accent)] shadow-sm' : 'mod-seg px-3 py-1 rounded-full text-[11px] font-medium text-[var(--text-muted)]';
      });
      document.querySelectorAll('.mod-card').forEach(c => {
        const a = c.dataset.mod === state.modifier;
        c.setAttribute('aria-checked', String(a));
        c.className = a ? 'mod-card t-press text-left p-4 rounded-2xl border-2 border-[var(--accent)] bg-[var(--accent-soft)] space-y-1.5' : 'mod-card t-press text-left p-4 rounded-2xl border-2 border-[var(--border-hairline)] bg-[var(--bg-subtle)] space-y-1.5';
      });

      // Scorers
      const sList = document.getElementById('scorer-list');
      sList.innerHTML = SCORERS.map(s => {
        const c = state.activeScorers.has(s.id);
        return `<div class="subtle-box p-3 flex items-center justify-between gap-3"><div><div class="text-xs font-bold">${esc(s.id)}</div><div class="text-[10px] font-mono text-[var(--text-muted)]">${esc(s.file)}</div></div><button type="button" role="switch" aria-checked="${c}" data-scorer="${s.id}" class="pill-switch"><span class="pill-switch-thumb"></span></button></div>`;
      }).join('');
      sList.querySelectorAll('[data-scorer]').forEach(sw => sw.addEventListener('click', () => {
        const id = sw.dataset.scorer;
        if (state.activeScorers.has(id)) {
          if (state.activeScorers.size <= 1) return;
          state.activeScorers.delete(id);
        } else state.activeScorers.add(id);
        syncAll();
      }));
      document.getElementById('scorer-count-pill').textContent = String(state.activeScorers.size);

      // Trials table
      document.getElementById('trial-table-body').innerHTML = state.trials.slice(0, 6).map(x => {
        const sel = x.id === state.selectedTrialId;
        return `<tr class="border-b border-[var(--border-hairline)] ${sel ? 'bg-[var(--accent-soft)]' : ''}"><td class="py-2 pr-3 font-mono font-semibold">#${x.id}</td><td class="py-2 px-2 font-mono">${x.target.toFixed(3)}</td><td class="py-2 px-2 font-mono">${x.kl.toFixed(3)}</td><td class="py-2 pl-2 text-right"><button type="button" data-pick="${x.id}" class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${sel ? 'bg-[var(--accent)] text-white' : 'subtle-box'}">${sel ? '●' : '→'}</button></td></tr>`;
      }).join('');
      document.querySelectorAll('[data-pick]').forEach(b => b.addEventListener('click', () => { state.selectedTrialId = Number(b.dataset.pick); syncAll(); }));
      document.getElementById('selected-trial-badge').textContent = `#${state.selectedTrialId ?? '--'}`;
      document.getElementById('manifest-preview').textContent = buildManifest();

      applyI18n();
      renderModelPicker();
      if (state.view === 'lab') renderKernelChart();
      if (state.view === 'trials') renderParetoChart();
      renderOfflineIcons();
    }

    function buildConfigPayload() {
      return {
        model: state.model.trim(),
        preset: state.presetId,
        quantization: state.quantBnb4 ? 'bnb_4bit' : 'none',
        batch_size: Math.max(0, Math.min(512, Number(state.batchSize) || 0)),
        n_trials: Math.max(1, Math.min(2000, Number(state.nTrials) || 100)),
        modifier: state.modifier,
        scorers: Array.from(state.activeScorers),
        kernel_strength: Math.max(0.1, Math.min(2.0, Number(state.kernelStrength) || 0.85)),
        norm_preservation: true,
        system_prompt: state.systemPrompt.trim()
      };
    }

    function validateConfigForRun() {
      if (!validateModelInput()) {
        showToast('Invalid model ID or path.');
        return null;
      }
      const payload = buildConfigPayload();
      const allowedModifiers = ['ARA', 'Abliteration'];
      const allowedScorers = new Set(SCORERS.map(s => s.id));
      if (!allowedModifiers.includes(payload.modifier)) {
        showToast('Invalid modifier selection.');
        return null;
      }
      if (!payload.scorers.length || !payload.scorers.every(s => allowedScorers.has(s))) {
        showToast('Select at least one valid scorer.');
        return null;
      }
      if (!Number.isFinite(payload.n_trials) || payload.n_trials < 1 || payload.n_trials > 2000) {
        showToast('Optuna trials must be between 1 and 2000.');
        return null;
      }
      return payload;
    }

    function stopJobStreams() {
      if (jobPollTimer) {
        clearInterval(jobPollTimer);
        jobPollTimer = null;
      }
      if (sseAbortController) {
        try { sseAbortController.abort(); } catch (e) {}
        sseAbortController = null;
      }
      pollFailStreak = 0;
    }

    function applyJobStatusSnapshot(data) {
      if (!data || !data.job_id) return;
      if (state.job.id && data.job_id !== state.job.id) return;
      state.job.id = data.job_id;
      state.job.status = data.status || state.job.status;
      state.job.exitCode = data.exit_code ?? state.job.exitCode;
      state.job.error = data.error || '';
      if (typeof data.log_count === 'number' && data.log_count > state.job.logCount) {
        state.job.logCount = data.log_count;
      }
      if (['completed', 'failed', 'cancelled'].includes(state.job.status)) {
        if (jobPollTimer) {
          clearInterval(jobPollTimer);
          jobPollTimer = null;
        }
      }
      renderRuntimeStatus();
    }

    async function streamJobLogs(jobId) {
      const base = window.HERETIC_STUDIO_BASE || '';
      if (!base || !window.HERETIC_STUDIO_TOKEN) return;
      const controller = new AbortController();
      sseAbortController = controller;
      try {
        // Bearer auth strictly in Authorization header — NEVER in URL query parameters
        const resp = await fetch(`${base}/api/jobs/${encodeURIComponent(jobId)}/logs`, {
          method: 'GET',
          headers: { ...authHeaders(), 'Accept': 'text/event-stream' },
          signal: controller.signal
        });
        if (!resp.ok || !resp.body) {
          throw new Error(`SSE HTTP ${resp.status}`);
        }
        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';
        let currentEvent = 'message';
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split(/\r?\n\r?\n/);
          buffer = frames.pop() || '';
          for (const frame of frames) {
            currentEvent = 'message';
            const dataLines = [];
            for (const rawLine of frame.split(/\r?\n/)) {
              if (rawLine.startsWith('event:')) {
                currentEvent = rawLine.slice(6).trim();
              } else if (rawLine.startsWith('data:')) {
                dataLines.push(rawLine.slice(5).replace(/^ /, ''));
              }
            }
            const payload = dataLines.join('\n');
            if (currentEvent === 'done') {
              if (['completed', 'failed', 'cancelled'].includes(payload)) {
                state.job.status = payload;
                renderRuntimeStatus();
              }
              await fetchJobStatusOnce(jobId);
              return;
            }
            if (payload) {
              state.job.logCount += 1;
              appendLogLine(payload);
              renderRuntimeStatus();
            }
          }
        }
        await fetchJobStatusOnce(jobId);
      } catch (e) {
        if (controller.signal.aborted) return;
        if (state.job.status === 'running' || state.job.status === 'starting') {
          appendLogLine(`[WARN] Log stream interrupted: ${e && e.message ? e.message : 'disconnected'}`);
          await fetchJobStatusOnce(jobId);
        }
      }
    }

    async function fetchJobStatusOnce(jobId) {
      const base = window.HERETIC_STUDIO_BASE || '';
      if (!base || !window.HERETIC_STUDIO_TOKEN) return;
      try {
        const resp = await fetch(`${base}/api/jobs/${encodeURIComponent(jobId)}`, {
          method: 'GET',
          headers: authHeaders()
        });
        if (!resp.ok) {
          if (resp.status === 401) {
            state.job.status = 'failed';
            state.job.error = 'Unauthorized (HTTP 401)';
            stopJobStreams();
            renderRuntimeStatus();
          }
          return;
        }
        pollFailStreak = 0;
        const data = await resp.json();
        applyJobStatusSnapshot(data);
      } catch (e) {
        pollFailStreak += 1;
        if (pollFailStreak >= 3) {
          state.backendConnected = false;
          state.backendStatus = 'disconnected';
          if (state.job.status === 'running' || state.job.status === 'starting') {
            state.job.status = 'disconnected';
            state.job.error = 'Backend connection lost.';
          }
          stopJobStreams();
          appendLogLine('[ERROR] Lost connection to local backend while polling job status.');
          renderRuntimeStatus();
        }
      }
    }

    async function startRealJob(dryRun) {
      if (state.backendStatus !== 'connected' || !window.HERETIC_STUDIO_BASE || !window.HERETIC_STUDIO_TOKEN) {
        showToast(t('quick.progress_blocked'));
        renderRuntimeStatus();
        return;
      }
      const config = validateConfigForRun();
      if (!config) return;

      if (!dryRun) {
        const proceed = window.confirm(
          `Start real Heretic CLI execution for "${config.model}"?\nThis may download model weights or use GPU resources.`
        );
        if (!proceed) return;
      }

      clearInterval(simInterval);
      stopJobStreams();
      const mode = dryRun ? 'dry_run' : 'live';
      state.job = { id: null, mode, status: 'starting', exitCode: null, error: '', logCount: 0, demoPct: 0 };
      renderRuntimeStatus();

      const base = window.HERETIC_STUDIO_BASE;
      try {
        const valResp = await fetch(`${base}/api/config/validate`, {
          method: 'POST',
          headers: { ...authHeaders(), 'Content-Type': 'application/json' },
          body: JSON.stringify({ config, raw_toml: buildToml() })
        });
        if (!valResp.ok) {
          const errBody = await valResp.json().catch(() => ({}));
          const detail = errBody.detail || `Validation HTTP ${valResp.status}`;
          state.job.status = 'failed';
          state.job.error = String(detail);
          appendLogLine(`[ERROR] Config validation failed: ${state.job.error}`);
          renderRuntimeStatus();
          showToast(state.job.error);
          return;
        }
        const valData = await valResp.json();
        if (!valData.valid) {
          state.job.status = 'failed';
          state.job.error = (valData.warnings && valData.warnings[0]) || 'Invalid v2.x configuration.';
          appendLogLine(`[ERROR] ${state.job.error}`);
          renderRuntimeStatus();
          showToast(state.job.error);
          return;
        }

        const startResp = await fetch(`${base}/api/jobs/start`, {
          method: 'POST',
          headers: { ...authHeaders(), 'Content-Type': 'application/json' },
          body: JSON.stringify({ config, dry_run: dryRun })
        });
        const startData = await startResp.json().catch(() => ({}));
        if (!startResp.ok) {
          state.job.status = 'failed';
          state.job.error = String(startData.detail || `Start HTTP ${startResp.status}`);
          appendLogLine(`[ERROR] Could not start job: ${state.job.error}`);
          renderRuntimeStatus();
          showToast(state.job.error);
          return;
        }

        state.job.id = startData.job_id;
        state.job.status = startData.status || 'running';
        state.job.exitCode = startData.exit_code ?? null;
        state.job.error = startData.error || '';
        state.job.logCount = startData.log_count || 0;
        appendLogLine(`[JOB ${startData.job_id}] Started (${mode}) status=${state.job.status}`);
        renderRuntimeStatus();

        void streamJobLogs(startData.job_id);
        if (state.job.status === 'running') {
          jobPollTimer = setInterval(() => {
            void fetchJobStatusOnce(startData.job_id);
          }, 1000);
        } else if (state.job.status === 'failed' && state.job.error) {
          showToast(state.job.error);
        }
      } catch (e) {
        state.backendConnected = false;
        state.backendStatus = 'disconnected';
        state.job.status = 'disconnected';
        state.job.error = e && e.message ? e.message : 'Network error';
        appendLogLine(`[ERROR] Backend connection lost: ${state.job.error}`);
        renderRuntimeStatus();
        showToast(t('quick.progress_disconnected'));
      }
    }

    async function cancelActiveJob() {
      const jobId = state.job.id;
      const base = window.HERETIC_STUDIO_BASE || '';
      if (!jobId || !base || !window.HERETIC_STUDIO_TOKEN) return;
      try {
        const resp = await fetch(`${base}/api/jobs/${encodeURIComponent(jobId)}/cancel`, {
          method: 'POST',
          headers: authHeaders()
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          showToast(String(data.detail || `Cancel HTTP ${resp.status}`));
          return;
        }
        stopJobStreams();
        state.job.status = data.status || 'cancelled';
        state.job.exitCode = data.exit_code ?? state.job.exitCode;
        state.job.error = '';
        appendLogLine(`[JOB ${jobId}] Cancelled by user.`);
        renderRuntimeStatus();
        showToast(t('quick.status_job_cancelled'));
      } catch (e) {
        state.backendConnected = false;
        state.backendStatus = 'disconnected';
        state.job.status = 'disconnected';
        stopJobStreams();
        renderRuntimeStatus();
        showToast(t('quick.progress_disconnected'));
      }
    }

    function runDemoSim() {
      if (!validateModelInput()) return;
      clearInterval(simInterval);
      stopJobStreams();
      state.job = { id: null, mode: 'demo', status: 'demo_running', exitCode: null, error: '', logCount: 0, demoPct: 0 };
      renderRuntimeStatus();
      simInterval = setInterval(() => {
        state.job.demoPct = Math.min(100, state.job.demoPct + 25);
        if (state.job.demoPct >= 100) {
          clearInterval(simInterval);
          state.job.status = 'demo_done';
          generateDemoTrials();
          showToast(t('quick.status_done'));
        }
        renderRuntimeStatus();
      }, 180);
    }

    function runSim() {
      if (state.runMode === 'demo') {
        runDemoSim();
      } else if (state.runMode === 'live') {
        void startRealJob(false);
      } else {
        void startRealJob(true);
      }
    }

    function bindEvents() {
      document.getElementById('win-minimize-btn').addEventListener('click', () => handleWindowControl('minimize'));
      document.getElementById('win-maximize-btn').addEventListener('click', () => handleWindowControl('toggle_maximize'));
      document.getElementById('win-close-btn').addEventListener('click', () => handleWindowControl('close'));

      document.querySelectorAll('[data-nav]').forEach(b => b.addEventListener('click', () => { state.view = b.dataset.nav; syncAll(); }));
      document.querySelectorAll('[data-goto]').forEach(b => b.addEventListener('click', () => { state.view = b.dataset.goto; syncAll(); }));
      document.querySelectorAll('[data-mod]').forEach(b => b.addEventListener('click', () => { state.modifier = b.dataset.mod; syncAll(); }));
      document.querySelectorAll('.quick-model-chip').forEach(b => b.addEventListener('click', () => { state.model = b.dataset.model; document.getElementById('model-input').value = state.model; syncAll(); }));

      document.getElementById('model-input').addEventListener('input', e => { state.model = e.target.value; document.getElementById('toml-output').textContent = buildToml(); document.getElementById('cli-output').textContent = buildCliCommand(); });
      const hfInput = document.getElementById('hf-search-input');
      if (hfInput) {
        hfInput.addEventListener('input', e => {
          state.modelQuery = e.target.value;
          clearTimeout(hfSearchTimer);
          hfSearchTimer = setTimeout(fetchModels, 300);
        });
      }
      const hfSort = document.getElementById('hf-sort-select');
      if (hfSort) hfSort.addEventListener('change', e => { state.modelSort = e.target.value; fetchModels(); });
      const hfGated = document.getElementById('hf-gated-select');
      if (hfGated) hfGated.addEventListener('change', e => { state.modelGated = e.target.value; fetchModels(); });
      document.querySelectorAll('.tier-pill').forEach(btn => {
        btn.addEventListener('click', () => {
          state.modelTier = btn.dataset.tier;
          state.modelResults = filterCuratedLocal();
          renderModelPicker();
        });
      });
      document.getElementById('validate-model-btn').addEventListener('click', validateModelInput);
      document.getElementById('quant-toggle').addEventListener('click', () => { state.quantBnb4 = !state.quantBnb4; syncAll(); });
      document.getElementById('sidebar-privacy-toggle').addEventListener('click', () => { state.privacyBlur = !state.privacyBlur; syncAll(); });
      document.getElementById('reduce-motion-toggle').addEventListener('click', () => { state.reduceMotion = !state.reduceMotion; syncAll(); });

      document.getElementById('lang-select').addEventListener('change', e => { state.langPref = e.target.value; savePrefs(); ensureLocaleLoaded(state.langPref); syncAll(); });
      document.getElementById('mobile-lang-select').addEventListener('change', e => { state.langPref = e.target.value; savePrefs(); ensureLocaleLoaded(state.langPref); syncAll(); });
      document.getElementById('theme-select').addEventListener('change', e => { state.themePref = e.target.value; savePrefs(); syncAll(); });
      document.getElementById('quick-theme-btn').addEventListener('click', () => {
        const order = ['system', 'light', 'dark'];
        state.themePref = order[(order.indexOf(state.themePref) + 1) % order.length];
        savePrefs(); syncAll();
      });

      document.getElementById('trials-slider').addEventListener('input', e => { state.nTrials = Number(e.target.value); syncAll(); });
      document.getElementById('batch-slider').addEventListener('input', e => { state.batchSize = Number(e.target.value); syncAll(); });
      document.getElementById('kernel-slider').addEventListener('input', e => { state.kernelStrength = Number(e.target.value); syncAll(); });
      document.getElementById('sys-prompt-input').addEventListener('input', e => { state.systemPrompt = e.target.value; syncAll(); });

      const runModeSel = document.getElementById('run-mode-select');
      if (runModeSel) {
        runModeSel.addEventListener('change', e => {
          state.runMode = e.target.value;
          renderRuntimeStatus();
        });
      }
      document.getElementById('run-sim-btn').addEventListener('click', runSim);
      const cancelBtn = document.getElementById('cancel-job-btn');
      if (cancelBtn) cancelBtn.addEventListener('click', () => { void cancelActiveJob(); });
      document.getElementById('quick-copy-cmd').addEventListener('click', () => copyText(buildCliCommand(), 'CLI'));
      document.getElementById('copy-toml-btn').addEventListener('click', () => copyText(buildToml(), 'config.toml'));
      document.getElementById('copy-cli-btn').addEventListener('click', () => copyText(buildCliCommand(), 'CLI'));
      document.getElementById('download-toml-btn').addEventListener('click', () => downloadFile('config.toml', buildToml()));
      document.getElementById('download-manifest-btn').addEventListener('click', () => downloadFile('reproduce.json', buildManifest(), 'application/json'));
      document.getElementById('reroll-trials-btn').addEventListener('click', () => { generateDemoTrials(); syncAll(); });
      document.getElementById('dryrun-btn').addEventListener('click', () => {
        if (state.backendStatus === 'connected') {
          void startRealJob(true);
        } else {
          showToast(t('quick.progress_blocked'));
          appendLogLine('[BLOCKED] ' + t('quick.progress_blocked'));
        }
      });
      document.getElementById('clear-logs-btn').addEventListener('click', () => { document.getElementById('log-console').textContent = ''; });
      document.getElementById('check-updates-btn').addEventListener('click', checkUpdates);
      document.getElementById('probe-backend-btn').addEventListener('click', () => probeBackend(true));

      if (mqlDark && mqlDark.addEventListener) {
        mqlDark.addEventListener('change', () => { if (state.themePref === 'system') syncAll(); });
      }
      window.addEventListener('beforeunload', stopJobStreams);
    }

    loadPrefs();
    generateDemoTrials();
    bindEvents();
    state.modelResults = filterCuratedLocal();
    syncAll();
    probeBackend(false);
