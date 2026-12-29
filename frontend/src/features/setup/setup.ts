// Heretic Studio Premium 7-Step Installer & First-Run Setup
// - UI UX Pro Max design system + Transitions.dev-inspired motion tokens + Open UI accessible controls
// - Supports native Tauri v2 Windows Installer Bootstrapper IPC and Linux/macOS First-Run Setup (#setup)
// License: AGPL-3.0-or-later

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

type ThemeMode = "light" | "dark" | "system";
type LocaleCode = "en" | "ko-KR" | "ja" | "zh-CN" | "de" | "es" | "fr" | "pt-BR";
type InstallPhase = "verify" | "extract" | "install" | "shortcuts" | "validate";

interface PreflightInfo {
  os: string;
  arch: string;
  runtimeName: string;
  runtimeOk: boolean;
  runtimeDetail: string;
  defaultPath: string;
  freeBytes: number;
  requiredBytes: number;
  existingInstallPath: string | null;
  existingInstallVersion: string | null;
  gpuName: string | null;
  gpuVramMb: number | null;
  hereticCliAvailable: boolean;
  hereticCliPath: string | null;
  nativeInstaller: boolean;
}

interface PathCheckResult {
  valid: boolean;
  errorCode: string | null;
  errorMessage: string | null;
  freeBytes: number;
  requiredBytes: number;
  existingInstall: boolean;
  existingVersion: string | null;
  writable: boolean;
}

interface InstallProgressEvent {
  phase: InstallPhase;
  percent: number | null;
  indeterminate: boolean;
  message: string;
}

interface InstallCompleteEvent {
  installPath: string;
  mainExe: string;
  sidecarExe: string;
  logPath: string;
  verifiedPe64: boolean;
}

interface InstallErrorEvent {
  cancelled: boolean;
  message: string;
  recoverable: boolean;
  rollbackStatus: string;
  rollbackDetail: string;
  logPath: string;
}

const APP_VERSION = "0.4.0-rc.1";
const LOCALES: LocaleCode[] = ["en", "ko-KR", "ja", "zh-CN", "de", "es", "fr", "pt-BR"];
const LOCALE_NAMES: Record<LocaleCode, string> = {
  en: "English",
  "ko-KR": "한국어",
  ja: "日本語",
  "zh-CN": "简体中文",
  de: "Deutsch",
  es: "Español",
  fr: "Français",
  "pt-BR": "Português (BR)",
};

const COPY: Record<LocaleCode, Record<string, string>> = {
  en: {
    subtitleInstaller: "Windows Installer",
    subtitleFirstRun: "First-Run Setup",
    modeInstaller: "Real Installer",
    modeFirstRun: "First-Run Setup",
    step0: "Welcome",
    step1: "License & System",
    step2: "Install Options",
    step3: "Ready to Install",
    step4: "Installing",
    step5: "Complete",
    step6: "Error & Rollback",
    welcomeTitle: "Welcome to Heretic Studio",
    welcomeDesc: "A security-hardened local desktop studio for Heretic v2.x with bundled backend sidecar, 8 languages, and VRAM-aware model workflows.",
    pillBundled: "Bundled Sidecar",
    pillOffline: "100% Offline UI",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "Display Language",
    themeLabel: "Appearance Theme",
    themeLight: "Light",
    themeDark: "Dark",
    themeSystem: "System",
    unsignedNotice: "Unsigned preview build (v0.4.0-rc.1). Windows SmartScreen or macOS Gatekeeper may ask for confirmation. Verify SHA-256 checksums before use.",
    startSetup: "Start Setup",
    next: "Continue",
    back: "Back",
    installNow: "Install Heretic Studio",
    cancel: "Cancel",
    close: "Close",
    finish: "Finish",
    retry: "Retry Installation",
    browse: "Browse…",
    licenseHeading: "License & System Check",
    licenseSub: "Review AGPL-3.0-or-later and verify required vs. optional components.",
    licenseCardTitle: "GNU Affero General Public License v3.0 or later",
    licenseSummary: "Heretic Studio is free software licensed under AGPL-3.0-or-later. Upstream p-e-w/heretic (heretic-llm) is an optional external CLI and is NOT vendored inside this installer. You may install and use the Studio GUI without a GPU or heretic-llm.",
    licenseAccept: "I accept the terms of the AGPL-3.0-or-later license.",
    licenseRequiredErr: "Please accept the AGPL-3.0-or-later license to continue.",
    reqCardTitle: "Required Environment",
    optCardTitle: "Optional AI / GPU Environment",
    reqBadge: "Required",
    optBadge: "Optional",
    optNote: "GPU and heretic-llm CLI are optional. Heretic Studio installs and runs normally even if they are not present yet.",
    labelOs: "Operating System",
    labelArch: "Architecture",
    labelDisk: "Free Disk Space",
    labelRuntime: "Desktop Runtime",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "Ready",
    statusWarn: "Attention",
    statusBlocked: "Blocked",
    statusDetected: "Detected",
    statusOptionalMissing: "Not installed (Optional)",
    optionsHeading: "Install Options",
    optionsSub: "Choose where to install Heretic Studio and configure shortcuts.",
    pathLabel: "Destination Folder",
    spaceSummary: "Required: {req} · Available: {free}",
    optDesktop: "Create Desktop shortcut",
    optDesktopDesc: "Adds a Heretic Studio shortcut to your desktop.",
    optStartMenu: "Create Start Menu / App launcher entry",
    optStartMenuDesc: "Registers Heretic Studio in the system application menu.",
    existingFoundTitle: "Existing installation detected ({ver})",
    existingFoundBody: "Installing to this folder will update/repair the existing Heretic Studio installation while preserving your user data (~/.heretic_studio).",
    modeFresh: "Fresh installation",
    modeUpdate: "Update / Repair existing installation",
    readyHeading: "Ready to Install",
    readySub: "Confirm the exact installation settings before any files are written.",
    summaryTarget: "Install Location",
    summaryMode: "Install Mode",
    summaryVersion: "Package Version",
    summarySpace: "Space Required / Free",
    summaryShortcuts: "Shortcuts",
    summaryIntegrity: "Payload Integrity",
    integrityOk: "SHA-256 verified before execution",
    shortcutsBoth: "Desktop + Start Menu",
    shortcutsDesktop: "Desktop only",
    shortcutsStart: "Start Menu only",
    shortcutsNone: "None",
    installingHeading: "Installing Heretic Studio",
    installingSub: "Applying verified packages. Please keep this window open.",
    phaseVerify: "Verify embedded NSIS engine SHA-256 integrity",
    phaseExtract: "Stage verified installation engine",
    phaseInstall: "Install Heretic Studio & bundled backend sidecar",
    phaseShortcuts: "Apply shortcut preferences",
    phaseValidate: "Verify installed executables & PE x86_64 headers",
    showLogs: "Show detailed log",
    hideLogs: "Hide detailed log",
    completeHeading: "Installation Complete",
    completeSub: "Heretic Studio v0.4.0-rc.1 has been installed and verified on your system.",
    completeVerified: "Verified main executable, sidecar binary, and uninstaller.",
    launchNow: "Launch Heretic Studio",
    openFolder: "Open Install Folder",
    errorHeading: "Installation Did Not Complete",
    cancelledHeading: "Installation Cancelled",
    errorSub: "No partial installation was marked as successful. Review details below.",
    rollbackTitle: "Rollback & Cleanup Status",
    logLocationLabel: "Diagnostic Log Path",
    copyLogPath: "Copy Path",
    copied: "Copied",
    dialogCancelTitle: "Cancel installation?",
    dialogCancelBody: "Cancelling stops the installer and rolls back newly written files without deleting your user data or models.",
    dialogKeep: "Continue Installing",
    dialogConfirm: "Cancel & Roll Back",
    firstRunDoneNote: "Heretic Studio is already installed. You can return to the Studio workspace directly.",
    openStudio: "Open Studio Workspace",
    errPathInvalid: "Please choose a valid writable folder path (not a drive root or system folder).",
    errDiskLow: "Not enough free disk space on the selected drive.",
  },
  "ko-KR": {
    subtitleInstaller: "Windows 설치 프로그램",
    subtitleFirstRun: "최초 실행 설정",
    modeInstaller: "실제 설치기",
    modeFirstRun: "최초 실행 설정",
    step0: "시작",
    step1: "라이선스 및 시스템",
    step2: "설치 옵션",
    step3: "설치 준비",
    step4: "설치 진행",
    step5: "설치 완료",
    step6: "오류 및 롤백",
    welcomeTitle: "Heretic Studio에 오신 것을 환영합니다",
    welcomeDesc: "독립 사이드카 백엔드, 8개 언어, VRAM 인지 모델 탐색기를 갖춘 Heretic v2.x용 보안 강화 로컬 데스크톱 스튜디오입니다.",
    pillBundled: "독립 사이드카 내장",
    pillOffline: "100% 오프라인 UI",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "표시 언어",
    themeLabel: "화면 테마",
    themeLight: "라이트",
    themeDark: "다크",
    themeSystem: "시스템",
    unsignedNotice: "미서명 출시 후보(v0.4.0-rc.1)입니다. Windows SmartScreen 또는 macOS Gatekeeper 확인창이 나타날 수 있으며, 설치 전 SHA-256 해시를 확인하세요.",
    startSetup: "설치 시작",
    next: "계속",
    back: "이전",
    installNow: "Heretic Studio 설치",
    cancel: "취소",
    close: "닫기",
    finish: "완료",
    retry: "다시 시도",
    browse: "경로 선택…",
    licenseHeading: "라이선스 및 시스템 확인",
    licenseSub: "AGPL-3.0-or-later 라이선스를 확인하고 필수 및 선택 환경을 점검합니다.",
    licenseCardTitle: "GNU Affero General Public License v3.0 이상",
    licenseSummary: "Heretic Studio는 AGPL-3.0-or-later 라이선스를 따릅니다. 원작 p-e-w/heretic(heretic-llm)은 별도 설치하는 선택적 외부 CLI이며 본 설치 파일에 포함되지 않습니다. GPU나 heretic-llm이 없어도 기본 GUI를 설치하고 사용할 수 있습니다.",
    licenseAccept: "AGPL-3.0-or-later 라이선스 약관에 동의합니다.",
    licenseRequiredErr: "계속 진행하려면 AGPL-3.0-or-later 라이선스에 동의해 주세요.",
    reqCardTitle: "필수 실행 환경",
    optCardTitle: "선택적 AI / GPU 환경",
    reqBadge: "필수",
    optBadge: "선택",
    optNote: "GPU와 heretic-llm CLI는 선택 사항입니다. 아직 설치되지 않았더라도 Heretic Studio GUI를 정상 설치할 수 있습니다.",
    labelOs: "운영체제",
    labelArch: "아키텍처",
    labelDisk: "사용 가능한 디스크 공간",
    labelRuntime: "데스크톱 런타임",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "준비됨",
    statusWarn: "확인 필요",
    statusBlocked: "차단됨",
    statusDetected: "감지됨",
    statusOptionalMissing: "미설치 (선택 사항)",
    optionsHeading: "설치 옵션",
    optionsSub: "Heretic Studio를 설치할 폴더와 바로가기 옵션을 선택하세요.",
    pathLabel: "설치 대상 경로",
    spaceSummary: "필요 공간: {req} · 여유 공간: {free}",
    optDesktop: "바탕화면 바로가기 만들기",
    optDesktopDesc: "바탕화면에 Heretic Studio 실행 아이콘을 생성합니다.",
    optStartMenu: "시작 메뉴 / 앱 런처 항목 추가",
    optStartMenuDesc: "시스템 애플리케이션 메뉴에 Heretic Studio를 등록합니다.",
    existingFoundTitle: "기존 설치본 감지됨 ({ver})",
    existingFoundBody: "이 경로에 설치하면 사용자 데이터(~/.heretic_studio)를 보존한 채 기존 Heretic Studio를 업데이트 또는 복구합니다.",
    modeFresh: "신규 설치",
    modeUpdate: "기존 설치 업데이트 / 복구",
    readyHeading: "설치 준비 완료",
    readySub: "실제 파일을 기록하기 전에 아래 변경 사항을 확인해 주세요.",
    summaryTarget: "설치 경로",
    summaryMode: "설치 방식",
    summaryVersion: "설치 버전",
    summarySpace: "필요 / 여유 공간",
    summaryShortcuts: "바로가기 옵션",
    summaryIntegrity: "설치 파일 무결성",
    integrityOk: "실행 전 SHA-256 무결성 검증",
    shortcutsBoth: "바탕화면 + 시작 메뉴",
    shortcutsDesktop: "바탕화면만",
    shortcutsStart: "시작 메뉴만",
    shortcutsNone: "생성 안 함",
    installingHeading: "Heretic Studio 설치 중",
    installingSub: "검증된 패키지를 설치하고 있습니다. 완료될 때까지 창을 유지해 주세요.",
    phaseVerify: "내장 NSIS 설치 엔진 SHA-256 무결성 검증",
    phaseExtract: "검증된 설치 엔진 준비",
    phaseInstall: "Heretic Studio 및 독립 사이드카 설치",
    phaseShortcuts: "바로가기 옵션 반영",
    phaseValidate: "설치된 실행 파일 및 PE x86_64 아키텍처 확인",
    showLogs: "상세 로그 펼치기",
    hideLogs: "상세 로그 접기",
    completeHeading: "설치가 완료되었습니다",
    completeSub: "Heretic Studio v0.4.0-rc.1 설치 및 실행 파일 검증이 정상 완료되었습니다.",
    completeVerified: "메인 실행 파일, 사이드카 바이너리 및 제거 프로그램 확인 완료.",
    launchNow: "Heretic Studio 실행",
    openFolder: "설치 경로 열기",
    errorHeading: "설치를 완료하지 못했습니다",
    cancelledHeading: "설치가 취소되었습니다",
    errorSub: "실패하거나 취소된 설치는 완료로 처리되지 않습니다. 아래 상세 내역을 확인하세요.",
    rollbackTitle: "롤백 및 정리 결과",
    logLocationLabel: "지원용 로그 위치",
    copyLogPath: "경로 복사",
    copied: "복사됨",
    dialogCancelTitle: "설치를 취소할까요?",
    dialogCancelBody: "취소하면 설치를 중단하고 새로 기록된 파일만 안전하게 롤백합니다. 기존 사용자 데이터와 모델은 삭제되지 않습니다.",
    dialogKeep: "계속 설치",
    dialogConfirm: "취소 및 롤백",
    firstRunDoneNote: "Heretic Studio가 이미 설치되어 있습니다. 바로 스튜디오 작업 화면으로 이동할 수 있습니다.",
    openStudio: "스튜디오 열기",
    errPathInvalid: "유효하고 쓰기 가능한 설치 폴더를 선택해 주세요 (드라이브 루트·시스템 폴더 불가).",
    errDiskLow: "선택한 드라이브의 디스크 여유 공간이 부족합니다.",
  },
  ja: {
    subtitleInstaller: "Windows インストーラー",
    subtitleFirstRun: "初回セットアップ",
    modeInstaller: "インストーラー",
    modeFirstRun: "初回セットアップ",
    step0: "ようこそ",
    step1: "ライセンスと環境",
    step2: "インストール設定",
    step3: "インストール準備",
    step4: "インストール中",
    step5: "完了",
    step6: "エラー・ロールバック",
    welcomeTitle: "Heretic Studio へようこそ",
    welcomeDesc: "独立サイドカー、8言語対応、VRAM可視化モデル管理を備えた Heretic v2.x 向けローカルデスクトップ環境です。",
    pillBundled: "サイドカー同梱",
    pillOffline: "完全オフラインUI",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "表示言語",
    themeLabel: "テーマ",
    themeLight: "ライト",
    themeDark: "ダーク",
    themeSystem: "システム",
    unsignedNotice: "未署名ビルド(v0.4.0-rc.1)です。Windows SmartScreen や macOS Gatekeeper が確認を表示する場合があります。",
    startSetup: "セットアップ開始",
    next: "続ける",
    back: "戻る",
    installNow: "Heretic Studio をインストール",
    cancel: "キャンセル",
    close: "閉じる",
    finish: "完了",
    retry: "再試行",
    browse: "参照…",
    licenseHeading: "ライセンスとシステム確認",
    licenseSub: "AGPL-3.0-or-later を確認し、必須および任意コンポーネントを検証します。",
    licenseCardTitle: "GNU Affero General Public License v3.0 以降",
    licenseSummary: "Heretic Studio は AGPL-3.0-or-later ライセンスで提供されます。p-e-w/heretic (heretic-llm) は任意の外部 CLI であり、本インストーラーには含まれません。",
    licenseAccept: "AGPL-3.0-or-later ライセンスに同意します。",
    licenseRequiredErr: "続行するにはライセンスへの同意が必要です。",
    reqCardTitle: "必須環境",
    optCardTitle: "任意の AI / GPU 環境",
    reqBadge: "必須",
    optBadge: "任意",
    optNote: "GPU と heretic-llm CLI は任意です。未導入でも基本 GUI をインストールできます。",
    labelOs: "OS",
    labelArch: "アーキテクチャ",
    labelDisk: "空きディスク容量",
    labelRuntime: "デスクトップランタイム",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "準備完了",
    statusWarn: "注意",
    statusBlocked: "ブロック",
    statusDetected: "検出済み",
    statusOptionalMissing: "未導入 (任意)",
    optionsHeading: "インストールオプション",
    optionsSub: "インストール先フォルダとショートカットを設定します。",
    pathLabel: "インストール先フォルダ",
    spaceSummary: "必要容量: {req} · 空き容量: {free}",
    optDesktop: "デスクトップにショートカットを作成",
    optDesktopDesc: "デスクトップに Heretic Studio のアイコンを追加します。",
    optStartMenu: "スタートメニュー / アプリランチャーに登録",
    optStartMenuDesc: "システムのアプリケーション一覧に登録します。",
    existingFoundTitle: "既存のインストールを検出 ({ver})",
    existingFoundBody: "ユーザーデータ(~/.heretic_studio)を保持したまま更新または修復します。",
    modeFresh: "新規インストール",
    modeUpdate: "既存インストールの更新・修復",
    readyHeading: "インストール準備完了",
    readySub: "書き込み開始前に設定内容を確認してください。",
    summaryTarget: "インストール先",
    summaryMode: "モード",
    summaryVersion: "バージョン",
    summarySpace: "必要 / 空き容量",
    summaryShortcuts: "ショートカット",
    summaryIntegrity: "整合性検証",
    integrityOk: "実行前に SHA-256 を検証",
    shortcutsBoth: "デスクトップ + スタートメニュー",
    shortcutsDesktop: "デスクトップのみ",
    shortcutsStart: "スタートメニューのみ",
    shortcutsNone: "なし",
    installingHeading: "Heretic Studio をインストール中",
    installingSub: "検証済みパッケージを適用しています。",
    phaseVerify: "内蔵 NSIS エンジンの SHA-256 検証",
    phaseExtract: "検証済みエンジンを展開",
    phaseInstall: "Heretic Studio とサイドカーをインストール",
    phaseShortcuts: "ショートカット設定を適用",
    phaseValidate: "実行ファイルと PE x86_64 ヘッダーを検証",
    showLogs: "詳細ログを表示",
    hideLogs: "詳細ログを隠す",
    completeHeading: "インストール完了",
    completeSub: "Heretic Studio v0.4.0-rc.1 のインストールと検証が完了しました。",
    completeVerified: "本体実行ファイル・サイドカー・アンインストーラーを確認済み。",
    launchNow: "Heretic Studio を起動",
    openFolder: "フォルダを開く",
    errorHeading: "インストールを完了できませんでした",
    cancelledHeading: "インストールをキャンセルしました",
    errorSub: "未完了のインストールは成功として扱われません。",
    rollbackTitle: "ロールバックとクリーンアップ結果",
    logLocationLabel: "ログ保存場所",
    copyLogPath: "パスをコピー",
    copied: "コピー済み",
    dialogCancelTitle: "インストールをキャンセルしますか？",
    dialogCancelBody: "中断して新規作成ファイルのみ安全にロールバックします。ユーザーデータは削除されません。",
    dialogKeep: "続行する",
    dialogConfirm: "キャンセルして戻す",
    firstRunDoneNote: "Heretic Studio は導入済みです。ワークスペースへ進めます。",
    openStudio: "スタジオを開く",
    errPathInvalid: "書き込み可能な有効なフォルダを指定してください。",
    errDiskLow: "選択したドライブの空き容量が不足しています。",
  },
  "zh-CN": {
    subtitleInstaller: "Windows 安装程序",
    subtitleFirstRun: "首次运行向导",
    modeInstaller: "安装程序",
    modeFirstRun: "首次设置",
    step0: "欢迎",
    step1: "许可与环境",
    step2: "安装选项",
    step3: "准备安装",
    step4: "正在安装",
    step5: "安装完成",
    step6: "错误与回滚",
    welcomeTitle: "欢迎使用 Heretic Studio",
    welcomeDesc: "面向 Heretic v2.x 的本地安全桌面工作室，内置独立后端 Sidecar、8 种语言与显存感知模型工作流。",
    pillBundled: "内置 Sidecar",
    pillOffline: "100% 离线界面",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "显示语言",
    themeLabel: "外观主题",
    themeLight: "浅色",
    themeDark: "深色",
    themeSystem: "跟随系统",
    unsignedNotice: "未签名预览版 (v0.4.0-rc.1)。Windows SmartScreen 或 macOS Gatekeeper 可能会提示确认，请核对 SHA-256。",
    startSetup: "开始安装",
    next: "继续",
    back: "上一步",
    installNow: "安装 Heretic Studio",
    cancel: "取消",
    close: "关闭",
    finish: "完成",
    retry: "重试安装",
    browse: "浏览…",
    licenseHeading: "许可协议与系统检查",
    licenseSub: "阅读 AGPL-3.0-or-later 并检查必需项与可选项。",
    licenseCardTitle: "GNU Affero 通用公共许可证 v3.0 或更高版本",
    licenseSummary: "Heretic Studio 采用 AGPL-3.0-or-later 许可。上游 p-e-w/heretic (heretic-llm) 为可选外部 CLI，未打包在本安装程序中。即使没有 GPU 也可安装基础 GUI。",
    licenseAccept: "我同意 AGPL-3.0-or-later 许可协议条款。",
    licenseRequiredErr: "请先同意 AGPL-3.0-or-later 许可协议。",
    reqCardTitle: "必需环境",
    optCardTitle: "可选 AI / GPU 环境",
    reqBadge: "必需",
    optBadge: "可选",
    optNote: "GPU 和 heretic-llm CLI 为可选项，未安装时仍可正常安装 Heretic Studio GUI。",
    labelOs: "操作系统",
    labelArch: "架构",
    labelDisk: "可用磁盘空间",
    labelRuntime: "桌面运行时",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "就绪",
    statusWarn: "注意",
    statusBlocked: "受阻",
    statusDetected: "已检测",
    statusOptionalMissing: "未安装 (可选)",
    optionsHeading: "安装选项",
    optionsSub: "选择安装路径并配置快捷方式。",
    pathLabel: "目标文件夹",
    spaceSummary: "所需空间: {req} · 可用空间: {free}",
    optDesktop: "创建桌面快捷方式",
    optDesktopDesc: "在桌面添加 Heretic Studio 图标。",
    optStartMenu: "添加到开始菜单 / 应用启动器",
    optStartMenuDesc: "在系统应用菜单中注册 Heretic Studio。",
    existingFoundTitle: "检测到已有安装 ({ver})",
    existingFoundBody: "安装到此目录将更新或修复现有安装，同时保留用户数据 (~/.heretic_studio)。",
    modeFresh: "全新安装",
    modeUpdate: "更新 / 修复现有安装",
    readyHeading: "准备安装",
    readySub: "在写入文件前确认所有安装设置。",
    summaryTarget: "安装路径",
    summaryMode: "安装模式",
    summaryVersion: "版本",
    summarySpace: "所需 / 可用空间",
    summaryShortcuts: "快捷方式",
    summaryIntegrity: "完整性校验",
    integrityOk: "执行前校验 SHA-256",
    shortcutsBoth: "桌面 + 开始菜单",
    shortcutsDesktop: "仅桌面",
    shortcutsStart: "仅开始菜单",
    shortcutsNone: "无",
    installingHeading: "正在安装 Heretic Studio",
    installingSub: "正在应用已验证的安装包，请保持窗口打开。",
    phaseVerify: "校验内置 NSIS 引擎 SHA-256",
    phaseExtract: "准备已验证的安装引擎",
    phaseInstall: "安装 Heretic Studio 与独立 Sidecar",
    phaseShortcuts: "配置快捷方式",
    phaseValidate: "校验主程序与 PE x86_64 架构",
    showLogs: "展开详细日志",
    hideLogs: "收起详细日志",
    completeHeading: "安装完成",
    completeSub: "Heretic Studio v0.4.0-rc.1 已完成安装并验证通过。",
    completeVerified: "已验证主程序、Sidecar 与卸载程序。",
    launchNow: "启动 Heretic Studio",
    openFolder: "打开安装目录",
    errorHeading: "安装未完成",
    cancelledHeading: "安装已取消",
    errorSub: "失败或取消的安装不会被标记为成功。",
    rollbackTitle: "回滚与清理状态",
    logLocationLabel: "诊断日志路径",
    copyLogPath: "复制路径",
    copied: "已复制",
    dialogCancelTitle: "确定取消安装吗？",
    dialogCancelBody: "取消将停止安装并安全回滚新写入的文件，不会删除您的用户数据或模型。",
    dialogKeep: "继续安装",
    dialogConfirm: "取消并回滚",
    firstRunDoneNote: "Heretic Studio 已安装，可直接进入工作区。",
    openStudio: "打开工作区",
    errPathInvalid: "请选择有效且可写的目标文件夹。",
    errDiskLow: "所选磁盘可用空间不足。",
  },
  de: {
    subtitleInstaller: "Windows-Installer",
    subtitleFirstRun: "Ersteinrichtung",
    modeInstaller: "Installer",
    modeFirstRun: "Ersteinrichtung",
    step0: "Willkommen",
    step1: "Lizenz & System",
    step2: "Optionen",
    step3: "Bereit",
    step4: "Installation",
    step5: "Fertig",
    step6: "Fehler & Rollback",
    welcomeTitle: "Willkommen bei Heretic Studio",
    welcomeDesc: "Gehärtete lokale Desktop-Oberfläche für Heretic v2.x mit integriertem Sidecar, 8 Sprachen und VRAM-Modell-Browser.",
    pillBundled: "Integrierter Sidecar",
    pillOffline: "100% Offline-UI",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "Sprache",
    themeLabel: "Design",
    themeLight: "Hell",
    themeDark: "Dunkel",
    themeSystem: "System",
    unsignedNotice: "Unsignierter Build (v0.4.0-rc.1). Windows SmartScreen oder macOS Gatekeeper können eine Bestätigung verlangen.",
    startSetup: "Setup starten",
    next: "Weiter",
    back: "Zurück",
    installNow: "Heretic Studio installieren",
    cancel: "Abbrechen",
    close: "Schließen",
    finish: "Fertigstellen",
    retry: "Erneut versuchen",
    browse: "Durchsuchen…",
    licenseHeading: "Lizenz & Systemprüfung",
    licenseSub: "AGPL-3.0-or-later prüfen und erforderliche sowie optionale Komponenten kontrollieren.",
    licenseCardTitle: "GNU Affero General Public License v3.0 oder neuer",
    licenseSummary: "Heretic Studio steht unter AGPL-3.0-or-later. p-e-w/heretic (heretic-llm) ist eine optionale externe CLI und nicht enthalten.",
    licenseAccept: "Ich akzeptiere die AGPL-3.0-or-later Lizenzbedingungen.",
    licenseRequiredErr: "Bitte akzeptieren Sie die Lizenz, um fortzufahren.",
    reqCardTitle: "Erforderliche Umgebung",
    optCardTitle: "Optionale KI-/GPU-Umgebung",
    reqBadge: "Erforderlich",
    optBadge: "Optional",
    optNote: "GPU und heretic-llm CLI sind optional. Die GUI kann auch ohne sie installiert werden.",
    labelOs: "Betriebssystem",
    labelArch: "Architektur",
    labelDisk: "Freier Speicher",
    labelRuntime: "Desktop-Laufzeit",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "Bereit",
    statusWarn: "Hinweis",
    statusBlocked: "Blockiert",
    statusDetected: "Erkannt",
    statusOptionalMissing: "Nicht installiert (Optional)",
    optionsHeading: "Installationsoptionen",
    optionsSub: "Zielordner und Verknüpfungen festlegen.",
    pathLabel: "Zielordner",
    spaceSummary: "Benötigt: {req} · Frei: {free}",
    optDesktop: "Desktop-Verknüpfung erstellen",
    optDesktopDesc: "Fügt eine Verknüpfung auf dem Desktop hinzu.",
    optStartMenu: "Startmenü- / App-Eintrag erstellen",
    optStartMenuDesc: "Registriert Heretic Studio im Anwendungsmenü.",
    existingFoundTitle: "Vorhandene Installation erkannt ({ver})",
    existingFoundBody: "Aktualisiert oder repariert die Installation und bewahrt Benutzerdaten (~/.heretic_studio).",
    modeFresh: "Neuinstallation",
    modeUpdate: "Aktualisieren / Reparieren",
    readyHeading: "Bereit zur Installation",
    readySub: "Überprüfen Sie die Einstellungen vor dem Schreibvorgang.",
    summaryTarget: "Zielpfad",
    summaryMode: "Modus",
    summaryVersion: "Version",
    summarySpace: "Benötigt / Frei",
    summaryShortcuts: "Verknüpfungen",
    summaryIntegrity: "Integrität",
    integrityOk: "SHA-256 vor Ausführung geprüft",
    shortcutsBoth: "Desktop + Startmenü",
    shortcutsDesktop: "Nur Desktop",
    shortcutsStart: "Nur Startmenü",
    shortcutsNone: "Keine",
    installingHeading: "Heretic Studio wird installiert",
    installingSub: "Verifizierte Pakete werden eingerichtet.",
    phaseVerify: "SHA-256 der eingebetteten NSIS-Engine prüfen",
    phaseExtract: "Verifizierte Installations-Engine bereitstellen",
    phaseInstall: "Heretic Studio & Sidecar installieren",
    phaseShortcuts: "Verknüpfungen anwenden",
    phaseValidate: "Binärdateien & PE x86_64 prüfen",
    showLogs: "Protokoll anzeigen",
    hideLogs: "Protokoll ausblenden",
    completeHeading: "Installation abgeschlossen",
    completeSub: "Heretic Studio v0.4.0-rc.1 wurde installiert und verifiziert.",
    completeVerified: "Hauptprogramm, Sidecar und Deinstaller bestätigt.",
    launchNow: "Heretic Studio starten",
    openFolder: "Ordner öffnen",
    errorHeading: "Installation fehlgeschlagen",
    cancelledHeading: "Installation abgebrochen",
    errorSub: "Eine abgebrochene Installation wird nicht als Erfolg gewertet.",
    rollbackTitle: "Rollback-Status",
    logLocationLabel: "Protokollpfad",
    copyLogPath: "Pfad kopieren",
    copied: "Kopiert",
    dialogCancelTitle: "Installation abbrechen?",
    dialogCancelBody: "Neu geschriebene Dateien werden sicher zurückgerollt. Benutzerdaten bleiben erhalten.",
    dialogKeep: "Weiter installieren",
    dialogConfirm: "Abbrechen & Rollback",
    firstRunDoneNote: "Heretic Studio ist bereits installiert.",
    openStudio: "Studio öffnen",
    errPathInvalid: "Bitte wählen Sie einen gültigen, beschreibbaren Ordner.",
    errDiskLow: "Nicht genügend freier Speicherplatz verfügbar.",
  },
  es: {
    subtitleInstaller: "Instalador de Windows",
    subtitleFirstRun: "Configuración inicial",
    modeInstaller: "Instalador",
    modeFirstRun: "Configuración",
    step0: "Inicio",
    step1: "Licencia y sistema",
    step2: "Opciones",
    step3: "Listo",
    step4: "Instalando",
    step5: "Completado",
    step6: "Error y reversión",
    welcomeTitle: "Bienvenido a Heretic Studio",
    welcomeDesc: "Estudio local reforzado para Heretic v2.x con sidecar integrado, 8 idiomas y navegador de modelos VRAM.",
    pillBundled: "Sidecar integrado",
    pillOffline: "UI 100% sin conexión",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "Idioma",
    themeLabel: "Tema",
    themeLight: "Claro",
    themeDark: "Oscuro",
    themeSystem: "Sistema",
    unsignedNotice: "Compilación sin firma (v0.4.0-rc.1). SmartScreen o Gatekeeper pueden solicitar confirmación.",
    startSetup: "Iniciar instalación",
    next: "Continuar",
    back: "Atrás",
    installNow: "Instalar Heretic Studio",
    cancel: "Cancelar",
    close: "Cerrar",
    finish: "Finalizar",
    retry: "Reintentar",
    browse: "Examinar…",
    licenseHeading: "Licencia y comprobación del sistema",
    licenseSub: "Revise AGPL-3.0-or-later y verifique requisitos obligatorios y opcionales.",
    licenseCardTitle: "GNU Affero General Public License v3.0 o posterior",
    licenseSummary: "Heretic Studio usa licencia AGPL-3.0-or-later. p-e-w/heretic (heretic-llm) es una CLI externa opcional y no está incluida.",
    licenseAccept: "Acepto los términos de la licencia AGPL-3.0-or-later.",
    licenseRequiredErr: "Debe aceptar la licencia AGPL-3.0-or-later para continuar.",
    reqCardTitle: "Entorno obligatorio",
    optCardTitle: "Entorno IA / GPU opcional",
    reqBadge: "Obligatorio",
    optBadge: "Opcional",
    optNote: "La GPU y heretic-llm son opcionales; la interfaz se instala sin ellos.",
    labelOs: "Sistema operativo",
    labelArch: "Arquitectura",
    labelDisk: "Espacio libre",
    labelRuntime: "Entorno de escritorio",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "Listo",
    statusWarn: "Atención",
    statusBlocked: "Bloqueado",
    statusDetected: "Detectado",
    statusOptionalMissing: "No instalado (Opcional)",
    optionsHeading: "Opciones de instalación",
    optionsSub: "Seleccione la ruta de destino y los accesos directos.",
    pathLabel: "Carpeta de destino",
    spaceSummary: "Requerido: {req} · Libre: {free}",
    optDesktop: "Crear acceso directo en el escritorio",
    optDesktopDesc: "Añade un icono de Heretic Studio en el escritorio.",
    optStartMenu: "Crear entrada en el menú Inicio",
    optStartMenuDesc: "Registra Heretic Studio en el menú de aplicaciones.",
    existingFoundTitle: "Instalación existente detectada ({ver})",
    existingFoundBody: "Actualizará o reparará la instalación preservando los datos de usuario (~/.heretic_studio).",
    modeFresh: "Instalación nueva",
    modeUpdate: "Actualizar / Reparar instalación",
    readyHeading: "Listo para instalar",
    readySub: "Confirme las opciones antes de escribir archivos.",
    summaryTarget: "Ubicación",
    summaryMode: "Modo",
    summaryVersion: "Versión",
    summarySpace: "Requerido / Libre",
    summaryShortcuts: "Accesos directos",
    summaryIntegrity: "Integridad",
    integrityOk: "SHA-256 verificado antes de ejecutar",
    shortcutsBoth: "Escritorio + Menú Inicio",
    shortcutsDesktop: "Solo escritorio",
    shortcutsStart: "Solo menú Inicio",
    shortcutsNone: "Ninguno",
    installingHeading: "Instalando Heretic Studio",
    installingSub: "Aplicando paquetes verificados.",
    phaseVerify: "Verificar SHA-256 del motor NSIS integrado",
    phaseExtract: "Preparar motor de instalación",
    phaseInstall: "Instalar Heretic Studio y sidecar",
    phaseShortcuts: "Aplicar accesos directos",
    phaseValidate: "Verificar ejecutables y PE x86_64",
    showLogs: "Mostrar registro",
    hideLogs: "Ocultar registro",
    completeHeading: "Instalación completada",
    completeSub: "Heretic Studio v0.4.0-rc.1 se instaló y verificó correctamente.",
    completeVerified: "Ejecutable principal, sidecar y desinstalador verificados.",
    launchNow: "Iniciar Heretic Studio",
    openFolder: "Abrir carpeta",
    errorHeading: "La instalación no se completó",
    cancelledHeading: "Instalación cancelada",
    errorSub: "Las instalaciones fallidas no se marcan como exitosas.",
    rollbackTitle: "Estado de reversión",
    logLocationLabel: "Ruta del registro",
    copyLogPath: "Copiar ruta",
    copied: "Copiado",
    dialogCancelTitle: "¿Cancelar instalación?",
    dialogCancelBody: "Se revertirán los archivos nuevos sin eliminar sus datos de usuario.",
    dialogKeep: "Seguir instalando",
    dialogConfirm: "Cancelar y revertir",
    firstRunDoneNote: "Heretic Studio ya está instalado.",
    openStudio: "Abrir Studio",
    errPathInvalid: "Elija una ruta de carpeta válida y escribible.",
    errDiskLow: "No hay suficiente espacio libre en disco.",
  },
  fr: {
    subtitleInstaller: "Installateur Windows",
    subtitleFirstRun: "Configuration initiale",
    modeInstaller: "Installateur",
    modeFirstRun: "Configuration",
    step0: "Accueil",
    step1: "Licence & Système",
    step2: "Options",
    step3: "Prêt",
    step4: "Installation",
    step5: "Terminé",
    step6: "Erreur & Rollback",
    welcomeTitle: "Bienvenue dans Heretic Studio",
    welcomeDesc: "Studio local sécurisé pour Heretic v2.x avec sidecar intégré, 8 langues et navigateur de modèles VRAM.",
    pillBundled: "Sidecar intégré",
    pillOffline: "UI 100% hors ligne",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "Langue",
    themeLabel: "Thème",
    themeLight: "Clair",
    themeDark: "Sombre",
    themeSystem: "Système",
    unsignedNotice: "Build non signé (v0.4.0-rc.1). SmartScreen ou Gatekeeper peut demander une confirmation.",
    startSetup: "Démarrer",
    next: "Continuer",
    back: "Retour",
    installNow: "Installer Heretic Studio",
    cancel: "Annuler",
    close: "Fermer",
    finish: "Terminer",
    retry: "Réessayer",
    browse: "Parcourir…",
    licenseHeading: "Licence et vérification du système",
    licenseSub: "Consultez AGPL-3.0-or-later et vérifiez les prérequis obligatoires et optionnels.",
    licenseCardTitle: "GNU Affero General Public License v3.0 ou ultérieure",
    licenseSummary: "Heretic Studio est sous licence AGPL-3.0-or-later. p-e-w/heretic (heretic-llm) est un CLI externe optionnel non inclus.",
    licenseAccept: "J'accepte les termes de la licence AGPL-3.0-or-later.",
    licenseRequiredErr: "Veuillez accepter la licence AGPL-3.0-or-later pour continuer.",
    reqCardTitle: "Environnement requis",
    optCardTitle: "Environnement IA / GPU optionnel",
    reqBadge: "Requis",
    optBadge: "Optionnel",
    optNote: "Le GPU et heretic-llm sont optionnels ; l'interface s'installe sans eux.",
    labelOs: "Système",
    labelArch: "Architecture",
    labelDisk: "Espace libre",
    labelRuntime: "Moteur bureau",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "Prêt",
    statusWarn: "Attention",
    statusBlocked: "Bloqué",
    statusDetected: "Détecté",
    statusOptionalMissing: "Non installé (Optionnel)",
    optionsHeading: "Options d'installation",
    optionsSub: "Choisissez le dossier de destination et les raccourcis.",
    pathLabel: "Dossier de destination",
    spaceSummary: "Requis : {req} · Disponible : {free}",
    optDesktop: "Créer un raccourci sur le Bureau",
    optDesktopDesc: "Ajoute une icône Heretic Studio sur le Bureau.",
    optStartMenu: "Ajouter au menu Démarrer / Lanceur",
    optStartMenuDesc: "Enregistre Heretic Studio dans le menu des applications.",
    existingFoundTitle: "Installation existante détectée ({ver})",
    existingFoundBody: "Met à jour ou répare l'installation tout en conservant vos données (~/.heretic_studio).",
    modeFresh: "Nouvelle installation",
    modeUpdate: "Mettre à jour / Réparer",
    readyHeading: "Prêt à installer",
    readySub: "Vérifiez les paramètres avant toute écriture.",
    summaryTarget: "Emplacement",
    summaryMode: "Mode",
    summaryVersion: "Version",
    summarySpace: "Requis / Libre",
    summaryShortcuts: "Raccourcis",
    summaryIntegrity: "Intégrité",
    integrityOk: "SHA-256 vérifié avant exécution",
    shortcutsBoth: "Bureau + Menu Démarrer",
    shortcutsDesktop: "Bureau uniquement",
    shortcutsStart: "Menu Démarrer uniquement",
    shortcutsNone: "Aucun",
    installingHeading: "Installation de Heretic Studio",
    installingSub: "Application des paquets vérifiés.",
    phaseVerify: "Vérification SHA-256 du moteur NSIS",
    phaseExtract: "Préparation du moteur vérifié",
    phaseInstall: "Installation de Heretic Studio et du sidecar",
    phaseShortcuts: "Configuration des raccourcis",
    phaseValidate: "Vérification des exécutables et PE x86_64",
    showLogs: "Afficher le journal",
    hideLogs: "Masquer le journal",
    completeHeading: "Installation terminée",
    completeSub: "Heretic Studio v0.4.0-rc.1 est installé et vérifié.",
    completeVerified: "Exécutable principal, sidecar et désinstallateur vérifiés.",
    launchNow: "Lancer Heretic Studio",
    openFolder: "Ouvrir le dossier",
    errorHeading: "Échec de l'installation",
    cancelledHeading: "Installation annulée",
    errorSub: "Une installation interrompue n'est jamais marquée comme réussie.",
    rollbackTitle: "État du rollback",
    logLocationLabel: "Chemin du journal",
    copyLogPath: "Copier",
    copied: "Copié",
    dialogCancelTitle: "Annuler l'installation ?",
    dialogCancelBody: "Les fichiers nouvellement créés seront supprimés sans toucher à vos données utilisateur.",
    dialogKeep: "Continuer",
    dialogConfirm: "Annuler et restaurer",
    firstRunDoneNote: "Heretic Studio est déjà installé.",
    openStudio: "Ouvrir Studio",
    errPathInvalid: "Veuillez choisir un dossier valide et accessible en écriture.",
    errDiskLow: "Espace disque insuffisant sur le lecteur sélectionné.",
  },
  "pt-BR": {
    subtitleInstaller: "Instalador do Windows",
    subtitleFirstRun: "Configuração inicial",
    modeInstaller: "Instalador",
    modeFirstRun: "Configuração",
    step0: "Início",
    step1: "Licença e Sistema",
    step2: "Opções",
    step3: "Pronto",
    step4: "Instalando",
    step5: "Concluído",
    step6: "Erro e Rollback",
    welcomeTitle: "Bem-vindo ao Heretic Studio",
    welcomeDesc: "Estúdio local seguro para Heretic v2.x com sidecar integrado, 8 idiomas e navegador de modelos VRAM.",
    pillBundled: "Sidecar integrado",
    pillOffline: "UI 100% offline",
    pillAgpl: "AGPL-3.0-or-later",
    langLabel: "Idioma",
    themeLabel: "Tema",
    themeLight: "Claro",
    themeDark: "Escuro",
    themeSystem: "Sistema",
    unsignedNotice: "Compilação não assinada (v0.4.0-rc.1). SmartScreen ou Gatekeeper pode pedir confirmação.",
    startSetup: "Iniciar instalação",
    next: "Continuar",
    back: "Voltar",
    installNow: "Instalar Heretic Studio",
    cancel: "Cancelar",
    close: "Fechar",
    finish: "Concluir",
    retry: "Tentar novamente",
    browse: "Procurar…",
    licenseHeading: "Licença e verificação do sistema",
    licenseSub: "Revise a licença AGPL-3.0-or-later e verifique requisitos obrigatórios e opcionais.",
    licenseCardTitle: "GNU Affero General Public License v3.0 ou posterior",
    licenseSummary: "Heretic Studio usa a licença AGPL-3.0-or-later. p-e-w/heretic (heretic-llm) é uma CLI externa opcional e não está empacotada aqui.",
    licenseAccept: "Aceito os termos da licença AGPL-3.0-or-later.",
    licenseRequiredErr: "Aceite a licença AGPL-3.0-or-later para continuar.",
    reqCardTitle: "Ambiente obrigatório",
    optCardTitle: "Ambiente IA / GPU opcional",
    reqBadge: "Obrigatório",
    optBadge: "Opcional",
    optNote: "GPU e heretic-llm são opcionais; a interface instala normalmente sem eles.",
    labelOs: "Sistema operacional",
    labelArch: "Arquitetura",
    labelDisk: "Espaço livre",
    labelRuntime: "Runtime desktop",
    labelGpu: "NVIDIA / GPU",
    labelCli: "Heretic CLI (v2.x)",
    statusReady: "Pronto",
    statusWarn: "Atenção",
    statusBlocked: "Bloqueado",
    statusDetected: "Detectado",
    statusOptionalMissing: "Não instalado (Opcional)",
    optionsHeading: "Opções de instalação",
    optionsSub: "Escolha o destino e configure os atalhos.",
    pathLabel: "Pasta de destino",
    spaceSummary: "Necessário: {req} · Disponível: {free}",
    optDesktop: "Criar atalho na Área de Trabalho",
    optDesktopDesc: "Adiciona um ícone do Heretic Studio na Área de Trabalho.",
    optStartMenu: "Adicionar ao Menu Iniciar / Aplicativos",
    optStartMenuDesc: "Registra o Heretic Studio no menu do sistema.",
    existingFoundTitle: "Instalação existente detectada ({ver})",
    existingFoundBody: "Atualizará ou reparará a instalação preservando seus dados (~/.heretic_studio).",
    modeFresh: "Nova instalação",
    modeUpdate: "Atualizar / Reparar instalação",
    readyHeading: "Pronto para instalar",
    readySub: "Confirme os detalhes antes de gravar arquivos.",
    summaryTarget: "Destino",
    summaryMode: "Modo",
    summaryVersion: "Versão",
    summarySpace: "Necessário / Livre",
    summaryShortcuts: "Atalhos",
    summaryIntegrity: "Integridade",
    integrityOk: "SHA-256 verificado antes da execução",
    shortcutsBoth: "Área de Trabalho + Menu Iniciar",
    shortcutsDesktop: "Apenas Área de Trabalho",
    shortcutsStart: "Apenas Menu Iniciar",
    shortcutsNone: "Nenhum",
    installingHeading: "Instalando Heretic Studio",
    installingSub: "Aplicando pacotes verificados.",
    phaseVerify: "Verificar SHA-256 do motor NSIS integrado",
    phaseExtract: "Preparar motor de instalação",
    phaseInstall: "Instalar Heretic Studio e sidecar",
    phaseShortcuts: "Configurar atalhos",
    phaseValidate: "Verificar executáveis e PE x86_64",
    showLogs: "Mostrar log detalhado",
    hideLogs: "Ocultar log detalhado",
    completeHeading: "Instalação concluída",
    completeSub: "Heretic Studio v0.4.0-rc.1 foi instalado e verificado.",
    completeVerified: "Executável principal, sidecar e desinstalador confirmados.",
    launchNow: "Abrir Heretic Studio",
    openFolder: "Abrir pasta",
    errorHeading: "A instalação não foi concluída",
    cancelledHeading: "Instalação cancelada",
    errorSub: "Instalações interrompidas nunca são marcadas como bem-sucedidas.",
    rollbackTitle: "Status do rollback",
    logLocationLabel: "Caminho do log",
    copyLogPath: "Copiar caminho",
    copied: "Copiado",
    dialogCancelTitle: "Cancelar instalação?",
    dialogCancelBody: "Apenas arquivos recém-gravados serão revertidos; seus dados de usuário permanecem seguros.",
    dialogKeep: "Continuar instalando",
    dialogConfirm: "Cancelar e reverter",
    firstRunDoneNote: "Heretic Studio já está instalado.",
    openStudio: "Abrir Studio",
    errPathInvalid: "Escolha uma pasta válida com permissão de escrita.",
    errDiskLow: "Espaço livre insuficiente na unidade selecionada.",
  },
};

const PHASES: InstallPhase[] = ["verify", "extract", "install", "shortcuts", "validate"];

interface State {
  step: number; // 0..6 (6 = error/cancelled)
  lang: LocaleCode;
  theme: ThemeMode;
  acceptedLicense: boolean;
  licenseError: boolean;
  installPath: string;
  createDesktopShortcut: boolean;
  createStartMenuShortcut: boolean;
  preflight: PreflightInfo;
  pathCheck: PathCheckResult;
  installing: boolean;
  phase: InstallPhase;
  completedPhases: Set<InstallPhase>;
  progressPercent: number | null;
  progressIndeterminate: boolean;
  progressMessage: string;
  logs: string[];
  showLogs: boolean;
  completeInfo: InstallCompleteEvent | null;
  errorInfo: InstallErrorEvent | null;
  cancelDialogOpen: boolean;
  copiedLogPath: boolean;
}

const params = new URLSearchParams(window.location.search);
if (params.get("embed") === "1") {
  document.documentElement.classList.add("embed-shell");
}

function detectChrome(): string {
  const forced = params.get("chrome");
  if (forced === "windows" || forced === "mac" || forced === "linux") return forced;
  const ua = navigator.userAgent || "";
  if (/Mac OS X|Macintosh/.test(ua)) return "mac";
  if (/Linux/.test(ua)) return "linux";
  return "windows";
}
document.documentElement.dataset.chrome = detectChrome();

function initialLang(): LocaleCode {
  const p = params.get("lang") as LocaleCode | null;
  if (p && LOCALES.includes(p)) return p;
  return "en";
}

function initialTheme(): ThemeMode {
  const p = params.get("theme") as ThemeMode | null;
  if (p === "light" || p === "dark" || p === "system") return p;
  return "system";
}

const isTauriRuntime = "__TAURI_INTERNALS__" in window;
const isInstallerMode = params.get("mode") === "installer";

const defaultPreflight: PreflightInfo = {
  os: detectChrome() === "mac" ? "macOS" : detectChrome() === "linux" ? "Linux" : "Windows",
  arch: detectChrome() === "mac" ? "aarch64" : "x86_64",
  runtimeName: detectChrome() === "mac" ? "WKWebView" : detectChrome() === "linux" ? "WebKitGTK 4.1" : "WebView2 Runtime",
  runtimeOk: true,
  runtimeDetail: "Available",
  defaultPath:
    detectChrome() === "mac"
      ? "/Applications/Heretic Studio.app"
      : detectChrome() === "linux"
        ? "/usr/bin/heretic-studio"
        : "C:\\Users\\Public\\Heretic Studio",
  freeBytes: 32 * 1024 * 1024 * 1024,
  requiredBytes: 95 * 1024 * 1024,
  existingInstallPath: null,
  existingInstallVersion: null,
  gpuName: null,
  gpuVramMb: null,
  hereticCliAvailable: false,
  hereticCliPath: null,
  nativeInstaller: isTauriRuntime && isInstallerMode,
};

const state: State = {
  step: 0,
  lang: initialLang(),
  theme: initialTheme(),
  acceptedLicense: false,
  licenseError: false,
  installPath: defaultPreflight.defaultPath,
  createDesktopShortcut: true,
  createStartMenuShortcut: true,
  preflight: { ...defaultPreflight },
  pathCheck: {
    valid: true,
    errorCode: null,
    errorMessage: null,
    freeBytes: defaultPreflight.freeBytes,
    requiredBytes: defaultPreflight.requiredBytes,
    existingInstall: false,
    existingVersion: null,
    writable: true,
  },
  installing: false,
  phase: "verify",
  completedPhases: new Set<InstallPhase>(),
  progressPercent: null,
  progressIndeterminate: true,
  progressMessage: "",
  logs: [],
  showLogs: false,
  completeInfo: null,
  errorInfo: null,
  cancelDialogOpen: false,
  copiedLogPath: false,
};

function t(key: string, vars: Record<string, string> = {}): string {
  const pack = COPY[state.lang] || COPY.en;
  let text = pack[key] ?? COPY.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    text = text.replace(`{${k}}`, v);
  }
  return text;
}

function esc(value: string): string {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
  if (bytes >= 1024 ** 2) return `${Math.round(bytes / 1024 ** 2)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

function applyTheme(): void {
  const dark =
    state.theme === "dark" ||
    (state.theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.dataset.theme = state.theme;
}

function announce(msg: string): void {
  const el = document.getElementById("sr-announcer");
  if (el) el.textContent = msg;
}

function renderTopbarControls(): void {
  document.documentElement.lang = state.lang;
  const sel = document.getElementById("topbar-lang") as HTMLSelectElement | null;
  if (sel) {
    sel.innerHTML = LOCALES.map(
      (code) => `<option value="${code}"${code === state.lang ? " selected" : ""}>${esc(LOCALE_NAMES[code])}</option>`,
    ).join("");
  }
  const themeBox = document.getElementById("topbar-theme");
  if (themeBox) {
    const items: [ThemeMode, string][] = [
      ["light", t("themeLight")],
      ["dark", t("themeDark")],
      ["system", t("themeSystem")],
    ];
    themeBox.innerHTML = items
      .map(
        ([mode, label]) =>
          `<button type="button" class="theme-chip" data-theme-set="${mode}" aria-pressed="${state.theme === mode}">${esc(label)}</button>`,
      )
      .join("");
  }
  const sub = document.getElementById("sidebar-subtitle");
  if (sub) sub.textContent = state.preflight.nativeInstaller ? t("subtitleInstaller") : t("subtitleFirstRun");
  const arch = document.getElementById("sidebar-arch");
  if (arch) arch.textContent = state.preflight.arch;
  const badge = document.getElementById("mode-badge");
  if (badge) {
    badge.textContent = state.preflight.nativeInstaller ? t("modeInstaller") : t("modeFirstRun");
    badge.className = `mode-badge${state.preflight.nativeInstaller ? " native" : ""}`;
  }
}

function renderSidebarSteps(): void {
  const nav = document.getElementById("step-nav");
  if (!nav) return;
  const visibleSteps = [0, 1, 2, 3, 4, 5];
  nav.innerHTML = visibleSteps
    .map((idx) => {
      const isErr = state.step === 6 && idx === 4;
      const isActive = state.step === idx;
      const isDone = (state.step > idx && state.step !== 6) || (state.step === 5 && idx <= 5);
      const cls = isErr ? "step-item error" : isActive ? "step-item active" : isDone ? "step-item done" : "step-item";
      const numContent = isErr ? "!" : isDone && !isActive ? "✓" : String(idx + 1);
      return `<div class="${cls}"${isActive ? ' aria-current="step"' : ""}><span class="step-num" aria-hidden="true">${numContent}</span><span>${esc(t(`step${idx}`))}</span></div>`;
    })
    .join("");

  const compact = document.getElementById("step-compact");
  if (compact) {
    const label = state.step === 6 ? t("step6") : `${state.step + 1} / 6 · ${t(`step${state.step}`)}`;
    compact.textContent = label;
  }
  const root = document.getElementById("setup-root");
  if (root) root.dataset.step = String(state.step);
}

function shortcutsSummary(): string {
  if (state.createDesktopShortcut && state.createStartMenuShortcut) return t("shortcutsBoth");
  if (state.createDesktopShortcut) return t("shortcutsDesktop");
  if (state.createStartMenuShortcut) return t("shortcutsStart");
  return t("shortcutsNone");
}

function renderPane(): void {
  const pane = document.getElementById("pane");
  if (!pane) return;

  if (state.step === 0) {
    const langOptions = LOCALES.map(
      (code) => `<option value="${code}"${code === state.lang ? " selected" : ""}>${esc(LOCALE_NAMES[code])}</option>`,
    ).join("");
    pane.innerHTML = `
      <div class="step-panel">
        <div class="hero-card stagger-1">
          <div class="hero-top">
            <div class="hero-emblem" aria-hidden="true">
              <svg viewBox="0 0 40 40" width="38" height="38">
                <path fill="#fff" d="M8 7h6.5v9.5h11V7H32v26h-6.5v-9.5h-11V33H8z"/>
              </svg>
            </div>
            <div>
              <h1 class="hero-title">${esc(t("welcomeTitle"))}</h1>
              <p class="hero-desc">${esc(t("welcomeDesc"))}</p>
            </div>
          </div>
          <div class="feature-pills">
            <span class="feature-pill">● ${esc(t("pillBundled"))}</span>
            <span class="feature-pill">● ${esc(t("pillOffline"))}</span>
            <span class="feature-pill">● ${esc(t("pillAgpl"))}</span>
          </div>
        </div>

        <div class="card stagger-2">
          <div class="pref-grid">
            <div>
              <label class="field-label" for="welcome-lang">${esc(t("langLabel"))}</label>
              <select id="welcome-lang" class="select-input">${langOptions}</select>
            </div>
            <div>
              <span class="field-label" id="welcome-theme-lbl">${esc(t("themeLabel"))}</span>
              <div class="segmented" role="group" aria-labelledby="welcome-theme-lbl">
                <button type="button" class="seg-btn" data-theme-set="light" aria-pressed="${state.theme === "light"}">${esc(t("themeLight"))}</button>
                <button type="button" class="seg-btn" data-theme-set="dark" aria-pressed="${state.theme === "dark"}">${esc(t("themeDark"))}</button>
                <button type="button" class="seg-btn" data-theme-set="system" aria-pressed="${state.theme === "system"}">${esc(t("themeSystem"))}</button>
              </div>
            </div>
          </div>
        </div>

        <div class="notice info stagger-3">
          <span class="notice-icon" aria-hidden="true">ℹ</span>
          <span>${esc(t("unsignedNotice"))}</span>
        </div>
      </div>
    `;
  } else if (state.step === 1) {
    const pf = state.preflight;
    const diskOk = pf.freeBytes >= pf.requiredBytes;
    const gpuText = pf.gpuName ? `${pf.gpuName}${pf.gpuVramMb ? ` (${pf.gpuVramMb} MiB)` : ""}` : t("statusOptionalMissing");
    const cliText = pf.hereticCliAvailable ? t("statusDetected") : t("statusOptionalMissing");
    pane.innerHTML = `
      <div class="step-panel">
        <h1 class="section-head">${esc(t("licenseHeading"))}</h1>
        <p class="section-sub">${esc(t("licenseSub"))}</p>

        <div class="card stagger-1">
          <div class="card-title">
            <span>${esc(t("licenseCardTitle"))}</span>
            <span class="status-badge opt">${esc(t("reqBadge"))}</span>
          </div>
          <div class="license-box" tabindex="0">${esc(t("licenseSummary"))}</div>
          <label class="check-option" for="accept-license-cb">
            <input id="accept-license-cb" type="checkbox"${state.acceptedLicense ? " checked" : ""} aria-required="true">
            <div>
              <div class="check-option-title">${esc(t("licenseAccept"))}</div>
            </div>
          </label>
          ${state.licenseError ? `<div class="notice danger" role="alert" style="margin-top:10px;margin-bottom:0;"><span class="notice-icon">!</span><span>${esc(t("licenseRequiredErr"))}</span></div>` : ""}
        </div>

        <div class="card stagger-2">
          <div class="card-title">
            <span>${esc(t("reqCardTitle"))}</span>
            <span class="status-badge ${diskOk && pf.runtimeOk ? "ok" : "danger"}">${diskOk && pf.runtimeOk ? "✓ " + esc(t("statusReady")) : "✕ " + esc(t("statusBlocked"))}</span>
          </div>
          <div class="check-grid">
            <div class="check-row"><span class="check-k">${esc(t("labelOs"))}</span><span class="check-v">${esc(pf.os)}</span></div>
            <div class="check-row"><span class="check-k">${esc(t("labelArch"))}</span><span class="check-v">${esc(pf.arch)}</span></div>
            <div class="check-row"><span class="check-k">${esc(t("labelDisk"))}</span><span class="check-v">${esc(fmtBytes(pf.freeBytes))}</span></div>
            <div class="check-row"><span class="check-k">${esc(t("labelRuntime"))}</span><span class="check-v">${esc(pf.runtimeName)} · ${pf.runtimeOk ? esc(t("statusReady")) : esc(t("statusWarn"))}</span></div>
          </div>
        </div>

        <div class="card stagger-3">
          <div class="card-title">
            <span>${esc(t("optCardTitle"))}</span>
            <span class="status-badge opt">${esc(t("optBadge"))}</span>
          </div>
          <div class="check-grid" style="margin-bottom:8px;">
            <div class="check-row"><span class="check-k">${esc(t("labelGpu"))}</span><span class="check-v">${esc(gpuText)}</span></div>
            <div class="check-row"><span class="check-k">${esc(t("labelCli"))}</span><span class="check-v">${esc(cliText)}</span></div>
          </div>
          <div style="font-size:12px;color:var(--text-muted);">${esc(t("optNote"))}</div>
        </div>
      </div>
    `;
  } else if (state.step === 2) {
    const pc = state.pathCheck;
    const isNative = state.preflight.nativeInstaller;
    pane.innerHTML = `
      <div class="step-panel">
        <h1 class="section-head">${esc(t("optionsHeading"))}</h1>
        <p class="section-sub">${esc(t("optionsSub"))}</p>

        <div class="card stagger-1">
          <label class="field-label" for="install-path-input">${esc(t("pathLabel"))}</label>
          <div class="path-row">
            <input id="install-path-input" class="text-input mono" type="text" value="${esc(state.installPath)}"${!isNative ? " readonly" : ""}>
            ${isNative ? `<button id="browse-path-btn" type="button" class="btn btn-secondary">${esc(t("browse"))}</button>` : ""}
          </div>
          <div class="disk-meter">
            <span>${esc(t("spaceSummary", { req: fmtBytes(pc.requiredBytes), free: fmtBytes(pc.freeBytes) }))}</span>
            <span class="status-badge ${pc.valid ? "ok" : "danger"}">${pc.valid ? "✓ " + esc(t("statusReady")) : "✕ " + esc(t("statusBlocked"))}</span>
          </div>
          ${!pc.valid && pc.errorMessage ? `<div class="notice danger" role="alert" style="margin-top:10px;margin-bottom:0;"><span class="notice-icon">!</span><span>${esc(pc.errorMessage)}</span></div>` : ""}
        </div>

        ${pc.existingInstall ? `
          <div class="notice info stagger-2">
            <span class="notice-icon" aria-hidden="true">↻</span>
            <div>
              <strong>${esc(t("existingFoundTitle", { ver: pc.existingVersion || APP_VERSION }))}</strong>
              <div style="margin-top:2px;">${esc(t("existingFoundBody"))}</div>
            </div>
          </div>
        ` : ""}

        <div class="card stagger-2">
          <div class="options-stack">
            <label class="check-option" for="opt-desktop-cb">
              <input id="opt-desktop-cb" type="checkbox"${state.createDesktopShortcut ? " checked" : ""}${!isNative ? " disabled" : ""}>
              <div>
                <div class="check-option-title">${esc(t("optDesktop"))}</div>
                <div class="check-option-desc">${esc(t("optDesktopDesc"))}</div>
              </div>
            </label>
            <label class="check-option" for="opt-startmenu-cb">
              <input id="opt-startmenu-cb" type="checkbox"${state.createStartMenuShortcut ? " checked" : ""}${!isNative ? " disabled" : ""}>
              <div>
                <div class="check-option-title">${esc(t("optStartMenu"))}</div>
                <div class="check-option-desc">${esc(t("optStartMenuDesc"))}</div>
              </div>
            </label>
          </div>
        </div>
      </div>
    `;
  } else if (state.step === 3) {
    const pc = state.pathCheck;
    pane.innerHTML = `
      <div class="step-panel">
        <h1 class="section-head">${esc(t("readyHeading"))}</h1>
        <p class="section-sub">${esc(t("readySub"))}</p>

        <div class="card stagger-1">
          <dl class="summary-list">
            <div class="summary-row"><dt class="summary-k">${esc(t("summaryTarget"))}</dt><dd class="summary-v" style="font-family:var(--font-mono);font-size:12px;">${esc(state.installPath)}</dd></div>
            <div class="summary-row"><dt class="summary-k">${esc(t("summaryMode"))}</dt><dd class="summary-v">${esc(pc.existingInstall ? t("modeUpdate") : t("modeFresh"))}</dd></div>
            <div class="summary-row"><dt class="summary-k">${esc(t("summaryVersion"))}</dt><dd class="summary-v">v${APP_VERSION}</dd></div>
            <div class="summary-row"><dt class="summary-k">${esc(t("summarySpace"))}</dt><dd class="summary-v">${esc(fmtBytes(pc.requiredBytes))} / ${esc(fmtBytes(pc.freeBytes))}</dd></div>
            <div class="summary-row"><dt class="summary-k">${esc(t("summaryShortcuts"))}</dt><dd class="summary-v">${esc(shortcutsSummary())}</dd></div>
            <div class="summary-row"><dt class="summary-k">${esc(t("summaryIntegrity"))}</dt><dd class="summary-v"><span class="status-badge ok">✓ ${esc(t("integrityOk"))}</span></dd></div>
          </dl>
        </div>

        ${!state.preflight.nativeInstaller ? `<div class="notice info stagger-2"><span class="notice-icon">ℹ</span><span>${esc(t("firstRunDoneNote"))}</span></div>` : ""}
      </div>
    `;
  } else if (state.step === 4) {
    const pct = state.progressPercent;
    const widthPct = pct !== null ? Math.max(8, Math.min(100, pct)) : 38;
    const phaseLabels: Record<InstallPhase, string> = {
      verify: t("phaseVerify"),
      extract: t("phaseExtract"),
      install: t("phaseInstall"),
      shortcuts: t("phaseShortcuts"),
      validate: t("phaseValidate"),
    };
    pane.innerHTML = `
      <div class="step-panel">
        <h1 class="section-head">${esc(t("installingHeading"))}</h1>
        <p class="section-sub">${esc(t("installingSub"))}</p>

        <div class="card stagger-1">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <strong id="install-current-msg">${esc(state.progressMessage || phaseLabels[state.phase])}</strong>
            <span style="font-family:var(--font-mono);font-size:12px;color:var(--text-muted);">${pct !== null ? `${pct}%` : "…"}</span>
          </div>
          <div
            class="progress-track${state.progressIndeterminate ? " indeterminate" : ""}"
            role="progressbar"
            aria-label="${esc(t("installingHeading"))}"
            aria-valuemin="0"
            aria-valuemax="100"
            ${pct !== null ? `aria-valuenow="${pct}"` : ""}
          >
            <div class="progress-fill" style="width:${widthPct}%"></div>
          </div>

          <div class="phase-list">
            ${PHASES.map((ph) => {
              const done = state.completedPhases.has(ph);
              const active = state.phase === ph && !done;
              const cls = done ? "phase-item done" : active ? "phase-item active" : "phase-item";
              const icon = done ? "✓" : active ? "▸" : "○";
              return `<div class="${cls}"><span aria-hidden="true">${icon}</span><span>${esc(phaseLabels[ph])}</span></div>`;
            }).join("")}
          </div>

          <button type="button" id="toggle-log-btn" class="log-toggle-btn" aria-expanded="${state.showLogs}">
            <span>${state.showLogs ? "▾" : "▸"}</span>
            <span>${esc(state.showLogs ? t("hideLogs") : t("showLogs"))}</span>
          </button>
          ${state.showLogs ? `<pre class="log-console" id="install-log-console">${esc(state.logs.join("\n") || "…")}</pre>` : ""}
        </div>
      </div>
    `;
  } else if (state.step === 5) {
    const ci = state.completeInfo;
    const installedPath = ci?.installPath || state.installPath;
    pane.innerHTML = `
      <div class="step-panel">
        <div class="card complete-hero stagger-1">
          <div class="check-circle" aria-hidden="true">
            <svg class="check-svg" viewBox="0 0 36 36" width="36" height="36" fill="none">
              <path d="M8 18.5L15 25.5L28 11.5" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" style="color:var(--ok)"/>
            </svg>
          </div>
          <h1 class="section-head">${esc(t("completeHeading"))}</h1>
          <p class="section-sub" style="margin-bottom:8px;">${esc(t("completeSub"))}</p>
          <div class="complete-path">${esc(installedPath)}</div>
          <div style="margin-top:12px;">
            <span class="status-badge ok">✓ ${esc(t("completeVerified"))}</span>
          </div>
        </div>
      </div>
    `;
  } else {
    const ei = state.errorInfo || {
      cancelled: false,
      message: "Installation interrupted.",
      recoverable: true,
      rollbackStatus: "clean",
      rollbackDetail: "No partial files left behind.",
      logPath: "",
    };
    pane.innerHTML = `
      <div class="step-panel">
        <h1 class="section-head">${esc(ei.cancelled ? t("cancelledHeading") : t("errorHeading"))}</h1>
        <p class="section-sub">${esc(t("errorSub"))}</p>

        <div class="notice danger stagger-1" role="alert">
          <span class="notice-icon" aria-hidden="true">!</span>
          <span>${esc(ei.message)}</span>
        </div>

        <div class="card stagger-2">
          <div class="card-title">
            <span>${esc(t("rollbackTitle"))}</span>
            <span class="status-badge ${ei.rollbackStatus === "clean" ? "ok" : "warn"}">${esc(ei.rollbackStatus.toUpperCase())}</span>
          </div>
          <div style="font-size:13px;color:var(--text-secondary);">${esc(ei.rollbackDetail)}</div>
        </div>

        ${ei.logPath ? `
          <div class="card stagger-3">
            <div class="card-title"><span>${esc(t("logLocationLabel"))}</span></div>
            <div class="path-row">
              <input class="text-input mono" type="text" value="${esc(ei.logPath)}" readonly>
              <button type="button" id="copy-log-path-btn" class="btn btn-secondary">${esc(state.copiedLogPath ? t("copied") : t("copyLogPath"))}</button>
            </div>
          </div>
        ` : ""}
      </div>
    `;
  }

  bindPaneEvents();
}

function renderActions(): void {
  const actions = document.getElementById("actions");
  if (!actions) return;

  if (state.step === 0) {
    actions.innerHTML = `
      <div class="actions-left"></div>
      <div class="actions-right">
        <button type="button" id="btn-next" class="btn btn-primary">${esc(t("startSetup"))} →</button>
      </div>
    `;
  } else if (state.step === 1) {
    const canContinue = state.preflight.runtimeOk && state.preflight.freeBytes >= state.preflight.requiredBytes;
    actions.innerHTML = `
      <div class="actions-left">
        <button type="button" id="btn-back" class="btn btn-ghost">← ${esc(t("back"))}</button>
      </div>
      <div class="actions-right">
        <button type="button" id="btn-next" class="btn btn-primary"${!canContinue ? " disabled" : ""}>${esc(t("next"))} →</button>
      </div>
    `;
  } else if (state.step === 2) {
    actions.innerHTML = `
      <div class="actions-left">
        <button type="button" id="btn-back" class="btn btn-ghost">← ${esc(t("back"))}</button>
      </div>
      <div class="actions-right">
        <button type="button" id="btn-next" class="btn btn-primary"${!state.pathCheck.valid ? " disabled" : ""}>${esc(t("next"))} →</button>
      </div>
    `;
  } else if (state.step === 3) {
    const isNative = state.preflight.nativeInstaller;
    actions.innerHTML = `
      <div class="actions-left">
        <button type="button" id="btn-back" class="btn btn-ghost">← ${esc(t("back"))}</button>
      </div>
      <div class="actions-right">
        <button type="button" id="btn-install" class="btn btn-primary">${esc(isNative ? t("installNow") : t("openStudio"))}</button>
      </div>
    `;
  } else if (state.step === 4) {
    actions.innerHTML = `
      <div class="actions-left"></div>
      <div class="actions-right">
        <button type="button" id="btn-cancel-install" class="btn btn-secondary">${esc(t("cancel"))}</button>
      </div>
    `;
  } else if (state.step === 5) {
    const isNative = state.preflight.nativeInstaller;
    actions.innerHTML = `
      <div class="actions-left">
        ${isNative ? `<button type="button" id="btn-open-folder" class="btn btn-secondary">${esc(t("openFolder"))}</button>` : ""}
      </div>
      <div class="actions-right">
        ${isNative ? `<button type="button" id="btn-launch" class="btn btn-primary">${esc(t("launchNow"))}</button>` : `<button type="button" id="btn-open-studio" class="btn btn-primary">${esc(t("openStudio"))}</button>`}
        <button type="button" id="btn-finish" class="btn btn-secondary">${esc(t("finish"))}</button>
      </div>
    `;
  } else {
    const recoverable = state.errorInfo?.recoverable !== false;
    actions.innerHTML = `
      <div class="actions-left">
        <button type="button" id="btn-back-options" class="btn btn-ghost">← ${esc(t("back"))}</button>
      </div>
      <div class="actions-right">
        ${recoverable ? `<button type="button" id="btn-retry" class="btn btn-primary">${esc(t("retry"))}</button>` : ""}
        <button type="button" id="btn-close-err" class="btn btn-secondary">${esc(t("close"))}</button>
      </div>
    `;
  }

  bindActionEvents();
}

function renderCancelDialog(): void {
  const backdrop = document.getElementById("cancel-dialog-backdrop");
  if (!backdrop) return;
  backdrop.hidden = !state.cancelDialogOpen;
  if (state.cancelDialogOpen) {
    const title = document.getElementById("cancel-dialog-title");
    const body = document.getElementById("cancel-dialog-body");
    const keep = document.getElementById("dialog-keep-btn");
    const confirm = document.getElementById("dialog-confirm-cancel-btn");
    if (title) title.textContent = t("dialogCancelTitle");
    if (body) body.textContent = t("dialogCancelBody");
    if (keep) keep.textContent = t("dialogKeep");
    if (confirm) confirm.textContent = t("dialogConfirm");
    keep?.focus();
  }
}

function renderAll(): void {
  applyTheme();
  renderTopbarControls();
  renderSidebarSteps();
  renderPane();
  renderActions();
  renderCancelDialog();
}

async function refreshPathValidation(): Promise<void> {
  if (state.preflight.nativeInstaller) {
    try {
      const result = await invoke<PathCheckResult>("validate_install_path", {
        path: state.installPath,
      });
      state.pathCheck = result;
    } catch (err) {
      state.pathCheck = {
        valid: false,
        errorCode: "ipc_error",
        errorMessage: String(err),
        freeBytes: state.preflight.freeBytes,
        requiredBytes: state.preflight.requiredBytes,
        existingInstall: false,
        existingVersion: null,
        writable: false,
      };
    }
  } else {
    const trimmed = state.installPath.trim();
    const ok = trimmed.length > 2 && !/[<>|?*]/.test(trimmed);
    state.pathCheck = {
      valid: ok,
      errorCode: ok ? null : "invalid_path",
      errorMessage: ok ? null : t("errPathInvalid"),
      freeBytes: state.preflight.freeBytes,
      requiredBytes: state.preflight.requiredBytes,
      existingInstall: Boolean(state.preflight.existingInstallPath),
      existingVersion: state.preflight.existingInstallVersion,
      writable: ok,
    };
  }
  renderAll();
}

function bindPaneEvents(): void {
  document.getElementById("welcome-lang")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value as LocaleCode;
    if (LOCALES.includes(val)) {
      state.lang = val;
      renderAll();
    }
  });

  document.querySelectorAll<HTMLButtonElement>("[data-theme-set]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.themeSet as ThemeMode;
      if (mode === "light" || mode === "dark" || mode === "system") {
        state.theme = mode;
        renderAll();
      }
    });
  });

  document.getElementById("accept-license-cb")?.addEventListener("change", (ev) => {
    state.acceptedLicense = (ev.target as HTMLInputElement).checked;
    if (state.acceptedLicense) state.licenseError = false;
    renderAll();
  });

  const pathInput = document.getElementById("install-path-input") as HTMLInputElement | null;
  if (pathInput) {
    let debounceTimer: number | undefined;
    pathInput.addEventListener("input", () => {
      state.installPath = pathInput.value.trim();
      if (debounceTimer) window.clearTimeout(debounceTimer);
      debounceTimer = window.setTimeout(() => {
        const activeId = document.activeElement?.id;
        const selStart = pathInput.selectionStart;
        const selEnd = pathInput.selectionEnd;
        void refreshPathValidation().then(() => {
          if (activeId === "install-path-input") {
            const nextInp = document.getElementById("install-path-input") as HTMLInputElement | null;
            if (nextInp) {
              nextInp.focus();
              if (selStart !== null && selEnd !== null) {
                try {
                  nextInp.setSelectionRange(selStart, selEnd);
                } catch {
                  // Ignore selection restoration errors
                }
              }
            }
          }
        });
      }, 240);
    });
    pathInput.addEventListener("change", () => {
      if (debounceTimer) window.clearTimeout(debounceTimer);
      state.installPath = pathInput.value.trim();
      void refreshPathValidation();
    });
  }

  document.getElementById("browse-path-btn")?.addEventListener("click", async () => {
    if (!state.preflight.nativeInstaller) return;
    try {
      const picked = await invoke<string | null>("pick_install_folder", {
        initialPath: state.installPath,
      });
      if (picked && picked.trim()) {
        state.installPath = picked.trim();
        await refreshPathValidation();
      }
    } catch {
      // User cancelled native picker
    }
  });

  document.getElementById("opt-desktop-cb")?.addEventListener("change", (ev) => {
    state.createDesktopShortcut = (ev.target as HTMLInputElement).checked;
  });

  document.getElementById("opt-startmenu-cb")?.addEventListener("change", (ev) => {
    state.createStartMenuShortcut = (ev.target as HTMLInputElement).checked;
  });

  document.getElementById("toggle-log-btn")?.addEventListener("click", () => {
    state.showLogs = !state.showLogs;
    renderPane();
  });

  document.getElementById("copy-log-path-btn")?.addEventListener("click", async () => {
    const p = state.errorInfo?.logPath;
    if (!p) return;
    try {
      await navigator.clipboard.writeText(p);
      state.copiedLogPath = true;
      renderPane();
    } catch {
      // Clipboard unavailable
    }
  });
}

function bindActionEvents(): void {
  document.getElementById("btn-back")?.addEventListener("click", () => {
    if (state.step > 0 && state.step < 4) {
      state.step -= 1;
      renderAll();
      announce(t(`step${state.step}`));
    }
  });

  document.getElementById("btn-next")?.addEventListener("click", async () => {
    if (state.step === 1 && !state.acceptedLicense) {
      state.licenseError = true;
      renderAll();
      announce(t("licenseRequiredErr"));
      return;
    }
    if (state.step === 1) {
      state.step = 2;
      await refreshPathValidation();
      announce(t("step2"));
      return;
    }
    if (state.step === 2) {
      const inp = document.getElementById("install-path-input") as HTMLInputElement | null;
      if (inp) {
        state.installPath = inp.value.trim();
      }
      await refreshPathValidation();
      if (!state.pathCheck.valid) return;
      state.step = 3;
      renderAll();
      announce(t("step3"));
      return;
    }
    state.step += 1;
    renderAll();
    announce(t(`step${state.step}`));
  });

  document.getElementById("btn-install")?.addEventListener("click", async () => {
    if (!state.preflight.nativeInstaller) {
      if (window.parent && window.parent !== window) {
        window.parent.location.hash = "";
      } else {
        window.location.hash = "";
      }
      return;
    }
    state.installing = true;
    state.step = 4;
    state.phase = "verify";
    state.completedPhases = new Set<InstallPhase>();
    state.progressPercent = 10;
    state.progressIndeterminate = true;
    state.progressMessage = t("phaseVerify");
    state.logs = [];
    state.completeInfo = null;
    state.errorInfo = null;
    renderAll();
    announce(t("installingHeading"));
    try {
      await invoke("start_install", {
        options: {
          installPath: state.installPath,
          createDesktopShortcut: state.createDesktopShortcut,
          createStartMenuShortcut: state.createStartMenuShortcut,
          language: state.lang,
        },
      });
    } catch (err) {
      state.installing = false;
      state.step = 6;
      state.errorInfo = {
        cancelled: false,
        message: String(err),
        recoverable: true,
        rollbackStatus: "clean",
        rollbackDetail: "Installer did not modify target files.",
        logPath: "",
      };
      renderAll();
    }
  });

  document.getElementById("btn-cancel-install")?.addEventListener("click", () => {
    state.cancelDialogOpen = true;
    renderCancelDialog();
  });

  document.getElementById("btn-launch")?.addEventListener("click", async () => {
    if (state.preflight.nativeInstaller) {
      await invoke("launch_installed_app", {
        installPath: state.completeInfo?.installPath || state.installPath,
      });
      await invoke("window_control", { action: "close" });
    }
  });

  document.getElementById("btn-open-folder")?.addEventListener("click", async () => {
    if (state.preflight.nativeInstaller) {
      await invoke("open_install_folder", {
        installPath: state.completeInfo?.installPath || state.installPath,
      });
    }
  });

  document.getElementById("btn-open-studio")?.addEventListener("click", () => {
    if (window.parent && window.parent !== window) {
      window.parent.location.hash = "";
    }
  });

  const closeWin = async () => {
    if (state.preflight.nativeInstaller) {
      await invoke("window_control", { action: "close" });
    } else if (window.parent && window.parent !== window) {
      window.parent.location.hash = "";
    }
  };
  document.getElementById("btn-finish")?.addEventListener("click", () => void closeWin());
  document.getElementById("btn-close-err")?.addEventListener("click", () => void closeWin());

  document.getElementById("btn-back-options")?.addEventListener("click", () => {
    state.step = 2;
    state.errorInfo = null;
    renderAll();
  });

  document.getElementById("btn-retry")?.addEventListener("click", () => {
    state.step = 3;
    state.errorInfo = null;
    renderAll();
  });
}

async function initBridges(): Promise<void> {
  // Topbar persistent controls
  document.getElementById("topbar-lang")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value as LocaleCode;
    if (LOCALES.includes(val)) {
      state.lang = val;
      renderAll();
    }
  });

  document.getElementById("topbar-theme")?.addEventListener("click", (ev) => {
    const btn = (ev.target as HTMLElement).closest<HTMLButtonElement>("[data-theme-set]");
    if (!btn) return;
    const mode = btn.dataset.themeSet as ThemeMode;
    if (mode === "light" || mode === "dark" || mode === "system") {
      state.theme = mode;
      renderAll();
    }
  });

  // Cancel confirmation dialog controls + Escape key
  document.getElementById("dialog-keep-btn")?.addEventListener("click", () => {
    state.cancelDialogOpen = false;
    renderCancelDialog();
    document.getElementById("btn-cancel-install")?.focus();
  });
  document.getElementById("dialog-confirm-cancel-btn")?.addEventListener("click", async () => {
    state.cancelDialogOpen = false;
    renderCancelDialog();
    if (state.preflight.nativeInstaller) {
      await invoke("cancel_install");
    } else {
      state.installing = false;
      state.step = 6;
      state.errorInfo = {
        cancelled: true,
        message: t("cancelledHeading"),
        recoverable: true,
        rollbackStatus: "clean",
        rollbackDetail: "Preview mode cancelled cleanly.",
        logPath: "",
      };
      renderAll();
    }
  });

  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && state.cancelDialogOpen) {
      ev.preventDefault();
      state.cancelDialogOpen = false;
      renderCancelDialog();
      document.getElementById("btn-cancel-install")?.focus();
    }
  });

  // System theme watcher
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (state.theme === "system") applyTheme();
  });

  // Native window control buttons
  const bindWin = (id: string, action: string) => {
    document.getElementById(id)?.addEventListener("click", async () => {
      if (state.step === 4 && action === "close") {
        state.cancelDialogOpen = true;
        renderCancelDialog();
        return;
      }
      if (state.preflight.nativeInstaller) {
        await invoke("window_control", { action });
      }
    });
  };
  bindWin("win-min", "minimize");
  bindWin("win-max", "maximize");
  bindWin("win-close", "close");
  bindWin("mac-min", "minimize");
  bindWin("mac-zoom", "maximize");
  bindWin("mac-close", "close");

  if (isTauriRuntime && isInstallerMode) {
    try {
      const pf = await invoke<PreflightInfo>("get_system_preflight");
      state.preflight = { ...pf, nativeInstaller: true };
      state.installPath = pf.existingInstallPath || pf.defaultPath;
    } catch {
      // Keep fallback defaults if IPC fails
    }

    try {
      await listen<InstallProgressEvent>("install-progress", (event) => {
        const payload = event.payload;
        const idx = PHASES.indexOf(payload.phase);
        for (let i = 0; i < idx; i += 1) {
          state.completedPhases.add(PHASES[i]);
        }
        state.phase = payload.phase;
        state.progressPercent = payload.percent;
        state.progressIndeterminate = payload.indeterminate;
        state.progressMessage = payload.message;
        renderAll();
      });

      await listen<string>("install-log", (event) => {
        state.logs.push(event.payload);
        if (state.logs.length > 400) state.logs.shift();
        const box = document.getElementById("install-log-console");
        if (box) {
          box.textContent = state.logs.join("\n");
          box.scrollTop = box.scrollHeight;
        }
      });

      await listen<InstallCompleteEvent>("install-complete", (event) => {
        state.installing = false;
        PHASES.forEach((p) => state.completedPhases.add(p));
        state.progressPercent = 100;
        state.progressIndeterminate = false;
        state.completeInfo = event.payload;
        state.step = 5;
        renderAll();
        announce(t("completeHeading"));
      });

      await listen<InstallErrorEvent>("install-error", (event) => {
        state.installing = false;
        state.errorInfo = event.payload;
        state.step = 6;
        renderAll();
        announce(event.payload.cancelled ? t("cancelledHeading") : t("errorHeading"));
      });
    } catch (err) {
      console.error("Installer event listener registration error:", err);
    }
  } else {
    // First-run setup mode inside installed Heretic Studio: probe local FastAPI /api/health if available
    try {
      const session = (window.parent as unknown as { __HERETIC_SESSION__?: { baseUrl?: string } })?.__HERETIC_SESSION__;
      const base = session?.baseUrl || "";
      if (base.startsWith("http://127.0.0.1")) {
        const res = await fetch(`${base}/api/health`, { cache: "no-store" });
        if (res.ok) {
          const h = await res.json();
          state.preflight.os = h.platform || state.preflight.os;
          state.preflight.gpuName = h.cuda_device_name || (h.accelerator === "mps" ? "Apple Silicon (MPS)" : null);
          state.preflight.hereticCliAvailable = Boolean(h.heretic_cli_available);
          state.preflight.hereticCliPath = h.heretic_cli_path || null;
        }
      }
    } catch {
      // Offline preview fallback
    }
  }

  // Deterministic QA step selector (for automated accessibility/DPI/visual QA only)
  const qaStep = params.get("qa_step");
  if (qaStep !== null && !isInstallerMode) {
    const num = Number(qaStep);
    if (Number.isInteger(num) && num >= 0 && num <= 6) {
      state.step = num;
      state.acceptedLicense = num >= 2;
      if (num === 4) {
        state.phase = "install";
        state.completedPhases = new Set<InstallPhase>(["verify", "extract"]);
        state.progressPercent = 55;
        state.progressIndeterminate = true;
        state.showLogs = true;
        state.logs = [
          "[INFO] Verified embedded NSIS engine SHA-256 digest.",
          "[INFO] Running verified Tauri NSIS installer engine...",
        ];
      } else if (num === 5) {
        state.completeInfo = {
          installPath: state.installPath,
          mainExe: `${state.installPath}\\heretic-studio.exe`,
          sidecarExe: `${state.installPath}\\heretic-studio-backend.exe`,
          logPath: "",
          verifiedPe64: true,
        };
      } else if (num === 6) {
        state.errorInfo = {
          cancelled: params.get("qa_cancelled") === "1",
          message: params.get("qa_cancelled") === "1" ? t("cancelledHeading") : "Installer exited with code 1 (disk space / permission check).",
          recoverable: true,
          rollbackStatus: "clean",
          rollbackDetail: "Removed staged temporary files. User data (~/.heretic_studio) untouched.",
          logPath: "C:\\Users\\Public\\HereticStudio\\logs\\installer.log",
        };
      }
    }
  }

  renderAll();
}

void initBridges();
