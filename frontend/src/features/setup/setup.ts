// @ts-nocheck
// Extracted from setup_ui.html for strict CSP (no 'unsafe-inline' in script-src).
(function () {
      var params = new URLSearchParams(location.search);
      if (params.get("embed") === "1") document.documentElement.classList.add("embed-shell");
      var theme = params.get("theme") || "system";
      if (theme !== "light" && theme !== "dark" && theme !== "system") theme = "system";
      var dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
      if (dark) document.documentElement.classList.add("dark");
      document.documentElement.dataset.theme = theme;
      var chrome = params.get("chrome");
      if (chrome !== "mac" && chrome !== "windows" && chrome !== "linux") {
        var platform = navigator.platform || "";
        var agent = navigator.userAgent || "";
        if (/Mac|iPhone|iPad/.test(platform) || /Mac OS X/.test(agent)) chrome = "mac";
        else if (/Linux/.test(platform) || /Linux/.test(agent)) chrome = "linux";
        else chrome = "windows";
      }
      document.documentElement.dataset.chrome = chrome;
      var lang = params.get("lang") || "en";
      document.documentElement.lang = lang;
      window.__pageErrors = [];
      window.addEventListener("error", function (event) {
        window.__pageErrors.push(String(event.message || "error"));
      });
      window.addEventListener("unhandledrejection", function (event) {
        window.__pageErrors.push(String(event.reason && event.reason.message || event.reason || "rejection"));
      });
    })();

const LOCALES = ["en", "ko-KR", "ja", "zh-CN", "de", "es", "fr", "pt-BR"];
    const LOCALE_NAMES = {
      en: "English",
      "ko-KR": "한국어",
      ja: "日本語",
      "zh-CN": "中文",
      de: "Deutsch",
      es: "Español",
      fr: "Français",
      "pt-BR": "Português (Brasil)"
    };
    const COPY = {
      en: {
        setup: "Setup", steps: ["Welcome", "System", "Options", "Install", "Done"],
        welcomeTitle: "Install Heretic Studio",
        welcomeBody: "A local desktop shell for the external heretic-llm CLI. This setup does not include p-e-w/heretic core source.",
        lang: "Language", theme: "Theme", light: "Light", dark: "Dark", system: "System",
        license: "I agree to the GNU Affero General Public License, version 3 or any later version (AGPL-3.0-or-later).",
        attribution: "Upstream: p-e-w/heretic. heretic-llm is optional and is not vendored here.",
        unsigned: "Unsigned build. Windows SmartScreen and macOS Gatekeeper may ask for confirmation.",
        next: "Continue", back: "Back", install: "Install", cancel: "Cancel",
        os: "Operating system", arch: "Architecture", python: "Python", disk: "Free disk",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "Install location", desktop: "Desktop shortcut", startMenu: "Start menu", launcher: "App launcher",
        heretic: "Also install heretic-llm", hereticHelp: "Optional external CLI from p-e-w/heretic. Leave this off to install the Studio shell only.",
        showLog: "Show step log", hideLog: "Hide step log",
        phaseDeps: "Checking dependencies", phaseCopy: "Copying files", phaseHash: "Verifying SHA-256", phaseShortcut: "Creating shortcuts",
        doneTitle: "Heretic Studio is ready", doneBody: "The files are in the folder below.",
        launch: "Launch Heretic Studio now", reveal: "Open install folder",
        previewNote: "Preview only. Nothing was written to disk.",
        needLicense: "Accept AGPL-3.0-or-later to continue.",
        cancelled: "Installation cancelled. Temporary files were removed.",
        errDestExists: "The install folder already exists. Choose another path or uninstall first.",
        choosePath: "Choose another path",
        uninstallContinue: "Remove the existing install and continue",
        logCheck: "Checking Python and disk space.",
        logCopy: "Copying files.",
        logVerify: "Verifying copied files.",
        logDiskOk: "Python 3.10+ and free disk space are sufficient.",
        logCopyFiles: "Copying Heretic Studio files.",
        logHash: "Checking SHA-256 digests.",
        logBackend: "Installing backend requirements.",
        logShortcut: "Creating shortcuts.",
        errNoManifest: "Nothing to uninstall. The install manifest was not found.",
        pyOk: "3.10+ found", pyBad: "3.10+ required", yes: "Yes", no: "No", unavailable: "Unavailable"
      },
      "ko-KR": {
        setup: "설치", steps: ["환영", "시스템", "옵션", "설치", "완료"],
        welcomeTitle: "Heretic Studio 설치",
        welcomeBody: "외부 heretic-llm CLI를 위한 로컬 데스크톱 셸입니다. 이 설치 프로그램에는 p-e-w/heretic 코어 소스가 들어 있지 않습니다.",
        lang: "언어", theme: "테마", light: "라이트", dark: "다크", system: "시스템",
        license: "GNU Affero General Public License 3판 또는 그 이후 버전(AGPL-3.0-or-later)에 동의합니다.",
        attribution: "출처: p-e-w/heretic. heretic-llm은 선택 사항이며 이 저장소에 포함하지 않습니다.",
        unsigned: "미서명 빌드입니다. Windows SmartScreen과 macOS Gatekeeper가 확인을 요청할 수 있습니다.",
        next: "계속", back: "뒤로", install: "설치", cancel: "취소",
        os: "운영 체제", arch: "아키텍처", python: "Python", disk: "디스크 여유",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "설치 위치", desktop: "바탕화면 바로가기", startMenu: "시작 메뉴", launcher: "앱 런처",
        heretic: "heretic-llm도 설치", hereticHelp: "p-e-w/heretic의 선택적 외부 CLI입니다. 끄면 Studio 셸만 설치합니다.",
        showLog: "단계 로그 보기", hideLog: "단계 로그 숨기기",
        phaseDeps: "의존성 확인", phaseCopy: "파일 복사", phaseHash: "SHA-256 검증", phaseShortcut: "바로가기 만들기",
        doneTitle: "Heretic Studio를 사용할 수 있습니다", doneBody: "파일은 아래 폴더에 있습니다.",
        launch: "지금 Heretic Studio 실행", reveal: "설치 폴더 열기",
        previewNote: "미리보기입니다. 디스크에는 아무것도 쓰지 않았습니다.",
        needLicense: "계속하려면 AGPL-3.0-or-later에 동의하세요.",
        cancelled: "설치를 취소했습니다. 임시 파일을 지웠습니다.",
        errDestExists: "설치 폴더가 이미 있습니다. 다른 경로를 고르거나 먼저 제거하세요.",
        choosePath: "다른 경로 고르기",
        uninstallContinue: "기존 설치를 제거하고 계속",
        logCheck: "Python과 디스크 공간을 확인하는 중입니다.",
        logCopy: "파일을 복사하는 중입니다.",
        logVerify: "복사한 파일을 검증하는 중입니다.",
        logDiskOk: "Python 3.10 이상과 디스크 공간이 충분합니다.",
        logCopyFiles: "Heretic Studio 파일을 복사하는 중입니다.",
        logHash: "SHA-256 다이제스트를 확인하는 중입니다.",
        logBackend: "백엔드 요구 사항을 설치하는 중입니다.",
        logShortcut: "바로가기를 만드는 중입니다.",
        errNoManifest: "제거할 설치가 없습니다. 설치 목록을 찾지 못했습니다.",
        pyOk: "3.10 이상", pyBad: "3.10 이상 필요", yes: "예", no: "아니오", unavailable: "없음"
      },
      ja: {
        setup: "セットアップ", steps: ["ようこそ", "システム", "オプション", "インストール", "完了"],
        welcomeTitle: "Heretic Studio のインストール",
        welcomeBody: "外部の heretic-llm CLI 向けローカルデスクトップです。p-e-w/heretic のコアソースは同梱しません。",
        lang: "言語", theme: "テーマ", light: "ライト", dark: "ダーク", system: "システム",
        license: "GNU Affero General Public License バージョン3、またはそれ以降のバージョン（AGPL-3.0-or-later）に同意します。",
        attribution: "出典: p-e-w/heretic。heretic-llm は任意の外部 CLI です。",
        unsigned: "未署名ビルドです。Windows SmartScreen と macOS Gatekeeper が確認を求めることがあります。",
        next: "続ける", back: "戻る", install: "インストール", cancel: "キャンセル",
        os: "OS", arch: "アーキテクチャ", python: "Python", disk: "空き容量",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "インストール先", desktop: "デスクトップ", startMenu: "スタートメニュー", launcher: "アプリランチャー",
        heretic: "heretic-llm もインストール", hereticHelp: "p-e-w/heretic の任意外部 CLI です。オフのときは Studio のみです。",
        showLog: "手順ログを表示", hideLog: "手順ログを隠す",
        phaseDeps: "依存関係を確認", phaseCopy: "ファイルをコピー", phaseHash: "SHA-256 を検証", phaseShortcut: "ショートカットを作成",
        doneTitle: "Heretic Studio の準備ができました", doneBody: "ファイルは下のフォルダにあります。",
        launch: "今すぐ Heretic Studio を起動", reveal: "インストール先を開く",
        previewNote: "プレビューです。ディスクには書き込んでいません。",
        needLicense: "続けるには AGPL-3.0-or-later への同意が必要です。",
        cancelled: "インストールを取り消しました。一時ファイルを削除しました。",
        errDestExists: "インストール先フォルダは既にあります。別のパスを選ぶか、先に削除してください。",
        choosePath: "別のパスを選ぶ",
        uninstallContinue: "既存のインストールを削除して続ける",
        logCheck: "Python とディスクの空き容量を確認しています。",
        logCopy: "ファイルをコピーしています。",
        logVerify: "コピーしたファイルを検証しています。",
        logDiskOk: "Python 3.10 以上と十分な空き容量があります。",
        logCopyFiles: "Heretic Studio のファイルをコピーしています。",
        logHash: "SHA-256 ダイジェストを確認しています。",
        logBackend: "バックエンドの依存関係をインストールしています。",
        logShortcut: "ショートカットを作成しています。",
        errNoManifest: "削除できるインストールがありません。マニフェストが見つかりません。",
        pyOk: "3.10 以上", pyBad: "3.10 以上が必要", yes: "はい", no: "いいえ", unavailable: "なし"
      },
      "zh-CN": {
        setup: "安装", steps: ["欢迎", "系统", "选项", "安装", "完成"],
        welcomeTitle: "安装 Heretic Studio",
        welcomeBody: "面向外部 heretic-llm CLI 的本地桌面程序。此安装包不包含 p-e-w/heretic 核心源码。",
        lang: "语言", theme: "主题", light: "浅色", dark: "深色", system: "系统",
        license: "我同意 GNU Affero 通用公共许可证第 3 版或任何后续版本（AGPL-3.0-or-later）。",
        attribution: "上游：p-e-w/heretic。heretic-llm 是可选的外部 CLI，不会被打包进来。",
        unsigned: "此构建未签名。Windows SmartScreen 和 macOS Gatekeeper 可能会要求确认。",
        next: "继续", back: "返回", install: "安装", cancel: "取消",
        os: "操作系统", arch: "架构", python: "Python", disk: "可用磁盘",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "安装位置", desktop: "桌面快捷方式", startMenu: "开始菜单", launcher: "应用启动器",
        heretic: "同时安装 heretic-llm", hereticHelp: "来自 p-e-w/heretic 的可选外部 CLI。关闭后只安装 Studio。",
        showLog: "显示步骤日志", hideLog: "隐藏步骤日志",
        phaseDeps: "正在检查依赖", phaseCopy: "正在复制文件", phaseHash: "正在校验 SHA-256", phaseShortcut: "正在创建快捷方式",
        doneTitle: "Heretic Studio 已就绪", doneBody: "文件位于下面的文件夹。",
        launch: "立即运行 Heretic Studio", reveal: "打开安装文件夹",
        previewNote: "这是预览。没有向磁盘写入任何内容。",
        needLicense: "继续前请同意 AGPL-3.0-or-later。",
        cancelled: "安装已取消。临时文件已删除。",
        errDestExists: "安装文件夹已存在。请选择其他路径，或先卸载。",
        choosePath: "选择其他路径",
        uninstallContinue: "卸载现有安装并继续",
        logCheck: "正在检查 Python 和磁盘空间。",
        logCopy: "正在复制文件。",
        logVerify: "正在验证已复制的文件。",
        logDiskOk: "Python 3.10 以上和磁盘空间足够。",
        logCopyFiles: "正在复制 Heretic Studio 文件。",
        logHash: "正在检查 SHA-256 摘要。",
        logBackend: "正在安装后端依赖。",
        logShortcut: "正在创建快捷方式。",
        errNoManifest: "没有可卸载的安装。未找到安装清单。",
        pyOk: "已找到 3.10+", pyBad: "需要 3.10+", yes: "是", no: "否", unavailable: "不可用"
      },
      de: {
        setup: "Einrichtung", steps: ["Willkommen", "System", "Optionen", "Installation", "Fertig"],
        welcomeTitle: "Heretic Studio installieren",
        welcomeBody: "Eine lokale Oberfläche für die externe heretic-llm-CLI. Der Kernquelltext von p-e-w/heretic ist nicht enthalten.",
        lang: "Sprache", theme: "Thema", light: "Hell", dark: "Dunkel", system: "System",
        license: "Ich akzeptiere die GNU Affero General Public License, Version 3 oder später (AGPL-3.0-or-later).",
        attribution: "Quelle: p-e-w/heretic. heretic-llm ist eine optionale externe CLI.",
        unsigned: "Unsignierter Build. Windows SmartScreen und macOS Gatekeeper können eine Bestätigung verlangen.",
        next: "Weiter", back: "Zurück", install: "Installieren", cancel: "Abbrechen",
        os: "Betriebssystem", arch: "Architektur", python: "Python", disk: "Freier Speicher",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "Installationsordner", desktop: "Desktopverknüpfung", startMenu: "Startmenü", launcher: "App-Starter",
        heretic: "heretic-llm ebenfalls installieren", hereticHelp: "Optionale externe CLI von p-e-w/heretic. Aus lassen, um nur Studio zu installieren.",
        showLog: "Schrittliste zeigen", hideLog: "Schrittliste verbergen",
        phaseDeps: "Abhängigkeiten prüfen", phaseCopy: "Dateien kopieren", phaseHash: "SHA-256 prüfen", phaseShortcut: "Verknüpfungen anlegen",
        doneTitle: "Heretic Studio ist bereit", doneBody: "Die Dateien liegen im Ordner unten.",
        launch: "Heretic Studio jetzt starten", reveal: "Installationsordner öffnen",
        previewNote: "Nur eine Vorschau. Es wurde nichts geschrieben.",
        needLicense: "Stimmen Sie AGPL-3.0-or-later zu, um fortzufahren.",
        cancelled: "Installation abgebrochen. Temporäre Dateien wurden entfernt.",
        errDestExists: "Der Installationsordner ist bereits vorhanden. Wählen Sie einen anderen Pfad oder deinstallieren Sie zuerst.",
        choosePath: "Anderen Pfad wählen",
        uninstallContinue: "Vorhandene Installation entfernen und fortfahren",
        logCheck: "Python und Speicherplatz werden geprüft.",
        logCopy: "Dateien werden kopiert.",
        logVerify: "Kopierte Dateien werden geprüft.",
        logDiskOk: "Python 3.10+ und genug freier Speicher sind vorhanden.",
        logCopyFiles: "Heretic-Studio-Dateien werden kopiert.",
        logHash: "SHA-256-Prüfsummen werden geprüft.",
        logBackend: "Backend-Abhängigkeiten werden installiert.",
        logShortcut: "Verknüpfungen werden angelegt.",
        errNoManifest: "Nichts zu deinstallieren. Das Installationsmanifest wurde nicht gefunden.",
        pyOk: "3.10+ gefunden", pyBad: "3.10+ erforderlich", yes: "Ja", no: "Nein", unavailable: "Nicht verfügbar"
      },
      es: {
        setup: "Instalación", steps: ["Bienvenida", "Sistema", "Opciones", "Instalación", "Listo"],
        welcomeTitle: "Instalar Heretic Studio",
        welcomeBody: "Un escritorio local para la CLI externa heretic-llm. No incluye el código de p-e-w/heretic.",
        lang: "Idioma", theme: "Tema", light: "Claro", dark: "Oscuro", system: "Sistema",
        license: "Acepto la GNU Affero General Public License, versión 3 o posterior (AGPL-3.0-or-later).",
        attribution: "Origen: p-e-w/heretic. heretic-llm es una CLI externa opcional.",
        unsigned: "Compilación sin firmar. Windows SmartScreen y macOS Gatekeeper pueden pedir confirmación.",
        next: "Continuar", back: "Atrás", install: "Instalar", cancel: "Cancelar",
        os: "Sistema", arch: "Arquitectura", python: "Python", disk: "Disco libre",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "Carpeta de instalación", desktop: "Acceso en el escritorio", startMenu: "Menú Inicio", launcher: "Lanzador de apps",
        heretic: "Instalar también heretic-llm", hereticHelp: "CLI externa opcional de p-e-w/heretic. Déjelo desactivado para instalar solo Studio.",
        showLog: "Mostrar registro", hideLog: "Ocultar registro",
        phaseDeps: "Comprobando dependencias", phaseCopy: "Copiando archivos", phaseHash: "Verificando SHA-256", phaseShortcut: "Creando accesos",
        doneTitle: "Heretic Studio está listo", doneBody: "Los archivos están en la carpeta de abajo.",
        launch: "Abrir Heretic Studio ahora", reveal: "Abrir carpeta de instalación",
        previewNote: "Solo es una vista previa. No se escribió nada en el disco.",
        needLicense: "Acepte AGPL-3.0-or-later para continuar.",
        cancelled: "Instalación cancelada. Se eliminaron los archivos temporales.",
        errDestExists: "La carpeta de instalación ya existe. Elija otra ruta o desinstale primero.",
        choosePath: "Elegir otra ruta",
        uninstallContinue: "Quitar la instalación existente y continuar",
        logCheck: "Comprobando Python y el espacio en disco.",
        logCopy: "Copiando archivos.",
        logVerify: "Verificando los archivos copiados.",
        logDiskOk: "Hay Python 3.10+ y espacio de disco suficiente.",
        logCopyFiles: "Copiando los archivos de Heretic Studio.",
        logHash: "Comprobando los resúmenes SHA-256.",
        logBackend: "Instalando los requisitos del backend.",
        logShortcut: "Creando accesos directos.",
        errNoManifest: "No hay nada que desinstalar. No se encontró el manifiesto.",
        pyOk: "3.10+ detectado", pyBad: "Se requiere 3.10+", yes: "Sí", no: "No", unavailable: "No disponible"
      },
      fr: {
        setup: "Installation", steps: ["Accueil", "Système", "Options", "Installation", "Terminé"],
        welcomeTitle: "Installer Heretic Studio",
        welcomeBody: "Un bureau local pour la CLI externe heretic-llm. Le code de p-e-w/heretic n'est pas inclus.",
        lang: "Langue", theme: "Thème", light: "Clair", dark: "Sombre", system: "Système",
        license: "J'accepte la GNU Affero General Public License, version 3 ou ultérieure (AGPL-3.0-or-later).",
        attribution: "Source : p-e-w/heretic. heretic-llm est une CLI externe facultative.",
        unsigned: "Build non signé. Windows SmartScreen et macOS Gatekeeper peuvent demander une confirmation.",
        next: "Continuer", back: "Retour", install: "Installer", cancel: "Annuler",
        os: "Système", arch: "Architecture", python: "Python", disk: "Disque libre",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "Dossier d'installation", desktop: "Raccourci du bureau", startMenu: "Menu Démarrer", launcher: "Lanceur d'apps",
        heretic: "Installer aussi heretic-llm", hereticHelp: "CLI externe facultative de p-e-w/heretic. Laissez désactivé pour n'installer que Studio.",
        showLog: "Afficher le journal", hideLog: "Masquer le journal",
        phaseDeps: "Vérification des dépendances", phaseCopy: "Copie des fichiers", phaseHash: "Vérification SHA-256", phaseShortcut: "Création des raccourcis",
        doneTitle: "Heretic Studio est prêt", doneBody: "Les fichiers sont dans le dossier ci-dessous.",
        launch: "Lancer Heretic Studio", reveal: "Ouvrir le dossier",
        previewNote: "Aperçu seulement. Rien n'a été écrit sur le disque.",
        needLicense: "Acceptez AGPL-3.0-or-later pour continuer.",
        cancelled: "Installation annulée. Les fichiers temporaires ont été supprimés.",
        errDestExists: "Le dossier d'installation existe déjà. Choisissez un autre chemin ou désinstallez d'abord.",
        choosePath: "Choisir un autre chemin",
        uninstallContinue: "Supprimer l'installation existante et continuer",
        logCheck: "Vérification de Python et de l'espace disque.",
        logCopy: "Copie des fichiers.",
        logVerify: "Vérification des fichiers copiés.",
        logDiskOk: "Python 3.10+ et l'espace disque sont suffisants.",
        logCopyFiles: "Copie des fichiers Heretic Studio.",
        logHash: "Vérification des empreintes SHA-256.",
        logBackend: "Installation des dépendances du backend.",
        logShortcut: "Création des raccourcis.",
        errNoManifest: "Rien à désinstaller. Le manifeste d'installation est introuvable.",
        pyOk: "3.10+ trouvé", pyBad: "3.10+ requis", yes: "Oui", no: "Non", unavailable: "Indisponible"
      },
      "pt-BR": {
        setup: "Instalação", steps: ["Boas-vindas", "Sistema", "Opções", "Instalação", "Concluído"],
        welcomeTitle: "Instalar o Heretic Studio",
        welcomeBody: "Uma área de trabalho local para a CLI externa heretic-llm. O código de p-e-w/heretic não está incluído.",
        lang: "Idioma", theme: "Tema", light: "Claro", dark: "Escuro", system: "Sistema",
        license: "Aceito a GNU Affero General Public License, versão 3 ou posterior (AGPL-3.0-or-later).",
        attribution: "Origem: p-e-w/heretic. heretic-llm é uma CLI externa opcional.",
        unsigned: "Build sem assinatura. O Windows SmartScreen e o macOS Gatekeeper podem pedir confirmação.",
        next: "Continuar", back: "Voltar", install: "Instalar", cancel: "Cancelar",
        os: "Sistema", arch: "Arquitetura", python: "Python", disk: "Disco livre",
        gpu: "GPU", vram: "VRAM", cuda: "CUDA", mps: "MPS",
        path: "Local de instalação", desktop: "Atalho na área de trabalho", startMenu: "Menu Iniciar", launcher: "Inicializador",
        heretic: "Instalar também o heretic-llm", hereticHelp: "CLI externa opcional de p-e-w/heretic. Desligado, instala só o Studio.",
        showLog: "Mostrar registro", hideLog: "Ocultar registro",
        phaseDeps: "Verificando dependências", phaseCopy: "Copiando arquivos", phaseHash: "Verificando SHA-256", phaseShortcut: "Criando atalhos",
        doneTitle: "O Heretic Studio está pronto", doneBody: "Os arquivos estão na pasta abaixo.",
        launch: "Abrir o Heretic Studio agora", reveal: "Abrir pasta de instalação",
        previewNote: "Só uma prévia. Nada foi gravado no disco.",
        needLicense: "Aceite AGPL-3.0-or-later para continuar.",
        cancelled: "Instalação cancelada. Os arquivos temporários foram removidos.",
        errDestExists: "A pasta de instalação já existe. Escolha outro caminho ou desinstale primeiro.",
        choosePath: "Escolher outro caminho",
        uninstallContinue: "Remover a instalação existente e continuar",
        logCheck: "Verificando o Python e o espaço em disco.",
        logCopy: "Copiando arquivos.",
        logVerify: "Verificando os arquivos copiados.",
        logDiskOk: "Python 3.10+ e espaço em disco são suficientes.",
        logCopyFiles: "Copiando os arquivos do Heretic Studio.",
        logHash: "Verificando os resumos SHA-256.",
        logBackend: "Instalando os requisitos do backend.",
        logShortcut: "Criando atalhos.",
        errNoManifest: "Nada para desinstalar. O manifesto de instalação não foi encontrado.",
        pyOk: "3.10+ encontrado", pyBad: "3.10+ necessário", yes: "Sim", no: "Não", unavailable: "Indisponível"
      }
    };
    const MESSAGE_KEYS = {
      "Checking Python and disk space.": "logCheck",
      "Copying files.": "logCopy",
      "Verifying copied files.": "logVerify",
      "Python 3.10+ and free disk space are sufficient.": "logDiskOk",
      "Copying Heretic Studio files.": "logCopyFiles",
      "Checking SHA-256 digests.": "logHash",
      "Installing backend requirements.": "logBackend",
      "Creating shortcuts.": "logShortcut",
      "The install folder already exists. Choose another path or uninstall first.": "errDestExists",
      "Installation cancelled. Temporary files were removed.": "cancelled",
      "Nothing to uninstall. The install manifest was not found.": "errNoManifest"
    };

    const RING = 2 * Math.PI * 44;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const params = new URLSearchParams(location.search);
    const state = {
      lang: LOCALES.indexOf(params.get("lang")) >= 0 ? params.get("lang") : "en",
      theme: ["light", "dark", "system"].indexOf(params.get("theme")) >= 0 ? params.get("theme") : (document.documentElement.dataset.theme || "system"),
      step: 1,
      direction: 1,
      accepted: false,
      desktop: true,
      startMenu: true,
      launcher: true,
      heretic: false,
      dest: "",
      logOpen: false,
      progress: 0,
      logs: [],
      cancelled: false,
      error: "",
      destExists: false,
      previewOnly: false,
      connected: false,
      diag: null,
      labels: { light: "", dark: "", system: "", min: "Minimize", max: "Maximize / Restore", close: "Close" },
      product: "Heretic Studio"
    };
    let timer = null;

    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (ch) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
      });
    }
    function t(key) {
      const pack = COPY[state.lang] || COPY.en;
      const value = pack[key];
      return value == null || value === "" ? COPY.en[key] : value;
    }
    function localizeMessage(text) {
      const key = MESSAGE_KEYS[String(text || "")];
      if (!key) return String(text || "");
      const translated = t(key);
      return translated == null || translated === "" ? String(text || "") : translated;
    }
    function bridge() {
      return window.pywebview && window.pywebview.api;
    }
    function el(tag, attrs, children) {
      const node = document.createElement(tag);
      Object.keys(attrs || {}).forEach(function (key) {
        if (key === "text") node.textContent = attrs[key];
        else if (key === "html") node.innerHTML = esc(attrs[key]);
        else node.setAttribute(key, attrs[key]);
      });
      (children || []).forEach(function (child) { if (child) node.appendChild(child); });
      return node;
    }
    function applyTheme(theme) {
      state.theme = theme;
      const dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
      document.documentElement.classList.toggle("dark", dark);
      document.documentElement.dataset.theme = theme;
    }
    function bytes(n) {
      const value = Number(n) || 0;
      if (value >= 1073741824) return (value / 1073741824).toFixed(1) + " GB";
      if (value >= 1048576) return Math.round(value / 1048576) + " MB";
      return Math.round(value / 1024) + " KB";
    }
    function previewDiag() {
      return {
        os: "Preview",
        arch: "x64",
        python: "3.12",
        python_ok: true,
        disk_free_bytes: 32 * 1073741824,
        gpu_name: t("unavailable"),
        vram_mb: null,
        cuda: false,
        mps: false
      };
    }
    async function loadPack(code) {
      const api = bridge();
      if (api && api.locale_json) {
        const data = await api.locale_json(code);
        if (data && !data.error) return data;
      }
      const response = await fetch("/locales/" + encodeURIComponent(code) + ".json", { cache: "no-store" });
      if (!response.ok) throw new Error("locale");
      return response.json();
    }
    async function applyLocale(code) {
      state.lang = LOCALES.indexOf(code) >= 0 ? code : "en";
      document.documentElement.lang = state.lang;
      try {
        const pack = await loadPack(state.lang);
        if (pack.app && pack.app.name) state.product = pack.app.name;
        if (pack.theme) {
          state.labels.light = pack.theme.light || t("light");
          state.labels.dark = pack.theme.dark || t("dark");
          state.labels.system = pack.theme.system || t("system");
        }
        if (pack.window) {
          state.labels.min = pack.window.minimize || state.labels.min;
          state.labels.max = pack.window.maximize || state.labels.max;
          state.labels.close = pack.window.close || state.labels.close;
        }
        document.documentElement.dataset.localeSource = "json";
      } catch (err) {
        state.labels.light = t("light");
        state.labels.dark = t("dark");
        state.labels.system = t("system");
        document.documentElement.dataset.localeSource = "embedded";
      }
    }
    function brandMark() {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 32 32");
      svg.setAttribute("aria-hidden", "true");
      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("width", "32");
      rect.setAttribute("height", "32");
      rect.setAttribute("rx", "8");
      rect.setAttribute("fill", "currentColor");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("fill", "#fff");
      path.setAttribute("d", "M7 7h5v6.5h8V7h5v18h-5v-6.5h-8V25H7z");
      svg.appendChild(rect);
      svg.appendChild(path);
      return svg;
    }
    function button(className, text, onClick, disabled) {
      const node = el("button", { class: className, type: "button", text: text });
      node.disabled = !!disabled;
      node.addEventListener("click", onClick);
      return node;
    }
    function renderNav() {
      const nav = document.getElementById("step-nav");
      nav.textContent = "";
      t("steps").forEach(function (name, index) {
        const item = el("button", { class: "step-link" + (state.step === index + 1 ? " active" : "") + (state.step > index + 1 ? " done" : ""), type: "button" });
        item.appendChild(el("i", { class: "bubble", text: String(index + 1) }));
        item.appendChild(el("span", { text: name }));
        item.addEventListener("click", function () {
          if (index + 1 < state.step) go(index + 1, -1);
        });
        nav.appendChild(item);
      });
      document.getElementById("step-compact").textContent = state.step + " / 5 · " + t("steps")[state.step - 1];
      document.getElementById("product-name").textContent = state.product + " " + t("setup");
      document.getElementById("win-min").setAttribute("aria-label", state.labels.min);
      document.getElementById("win-min").title = state.labels.min;
      document.getElementById("win-max").setAttribute("aria-label", state.labels.max);
      document.getElementById("win-max").title = state.labels.max;
      document.getElementById("win-close").setAttribute("aria-label", state.labels.close);
      document.getElementById("win-close").title = state.labels.close;
      document.getElementById("mac-min").setAttribute("aria-label", state.labels.min);
      document.getElementById("mac-zoom").setAttribute("aria-label", state.labels.max);
      document.getElementById("mac-close").setAttribute("aria-label", state.labels.close);
    }
    function render() {
      document.querySelector("main").classList.toggle("welcome-step", state.step === 1);
      renderNav();
      const pane = document.getElementById("pane");
      const actions = document.getElementById("actions");
      pane.textContent = "";
      actions.textContent = "";
      if (!reduced) {
        pane.classList.remove("step-in", "step-back");
        void pane.offsetWidth;
        pane.classList.add(state.direction < 0 ? "step-back" : "step-in");
      }
      if (state.step === 1) renderWelcome(pane, actions);
      else if (state.step === 2) renderSystem(pane, actions);
      else if (state.step === 3) renderOptions(pane, actions);
      else if (state.step === 4) renderInstall(pane, actions);
      else renderDone(pane, actions);
    }
    function renderWelcome(pane, actions) {
      const sheet = el("div", { class: "welcome-sheet" });
      const card = el("div", { class: "card welcome-card" });
      const brand = el("div", { class: "brand-block" });
      const badge = el("span", { class: "welcome-mark" });
      badge.appendChild(brandMark());
      const copy = el("div", { class: "brand-copy" });
      copy.appendChild(el("h1", { text: t("welcomeTitle") }));
      copy.appendChild(el("p", { class: "lede", text: t("welcomeBody") }));
      brand.appendChild(badge);
      brand.appendChild(copy);
      card.appendChild(brand);
      const grid = el("div", { class: "grid" });
      const langField = el("label", { class: "field" });
      langField.appendChild(el("span", { text: t("lang") }));
      const select = el("select", { id: "lang-select" });
      LOCALES.forEach(function (code) {
        const option = el("option", { value: code, text: LOCALE_NAMES[code] });
        if (code === state.lang) option.setAttribute("selected", "selected");
        select.appendChild(option);
      });
      select.value = state.lang;
      select.addEventListener("change", function () {
        applyLocale(select.value).then(render);
      });
      langField.appendChild(select);
      const themeField = el("div", { class: "field" });
      themeField.appendChild(el("span", { text: t("theme") }));
      const themes = el("div", { class: "themes", role: "group" });
      ["light", "dark", "system"].forEach(function (name) {
        const label = state.labels[name] || t(name);
        const item = el("button", { type: "button", text: label, "aria-pressed": state.theme === name ? "true" : "false" });
        item.addEventListener("click", function () { applyTheme(name); render(); });
        themes.appendChild(item);
      });
      themeField.appendChild(themes);
      grid.appendChild(langField);
      grid.appendChild(themeField);
      card.appendChild(grid);
      const check = el("label", { class: "check" });
      const input = el("input", { id: "license", type: "checkbox" });
      input.checked = state.accepted;
      input.addEventListener("change", function () {
        state.accepted = input.checked;
        state.error = "";
        const next = document.getElementById("next-btn");
        if (next) next.disabled = !state.accepted;
      });
      check.appendChild(input);
      check.appendChild(el("span", { text: t("license") }));
      card.appendChild(check);
      const notes = el("div", { class: "welcome-notes" });
      notes.appendChild(el("p", { class: "note", text: t("attribution") }));
      notes.appendChild(el("p", { class: "note", text: t("unsigned") }));
      card.appendChild(notes);
      const flow = el("ol", { class: "flow" });
      t("steps").forEach(function (name, index) {
        const item = el("li", { class: "flow-item" + (index === 0 ? " current" : "") });
        item.appendChild(el("span", { class: "flow-index", text: String(index + 1) }));
        item.appendChild(el("span", { text: name }));
        flow.appendChild(item);
      });
      card.appendChild(flow);
      if (state.error) card.appendChild(el("p", { class: "error", text: state.error }));
      const row = el("div", { class: "welcome-actions" });
      row.appendChild(button("btn primary", t("next"), function () {
        if (!state.accepted) { state.error = t("needLicense"); render(); return; }
        go(2, 1);
      }, !state.accepted));
      row.lastChild.id = "next-btn";
      card.appendChild(row);
      sheet.appendChild(card);
      pane.appendChild(sheet);
      actions.textContent = "";
    }
    function renderSystem(pane, actions) {
      const diag = state.diag || previewDiag();
      pane.appendChild(el("h1", { text: t("steps")[1] }));
      const card = el("div", { class: "card diag" });
      const rows = [
        [t("os"), diag.os || ""],
        [t("arch"), diag.arch || ""],
        [t("python"), (diag.python || "") + " · " + (diag.python_ok ? t("pyOk") : t("pyBad"))],
        [t("disk"), bytes(diag.disk_free_bytes)],
        [t("gpu"), diag.gpu_name || t("unavailable")],
        [t("vram"), diag.vram_mb == null ? t("unavailable") : String(diag.vram_mb) + " MB"],
        [t("cuda"), diag.cuda ? t("yes") : t("no")],
        [t("mps"), diag.mps ? t("yes") : t("no")]
      ];
      rows.forEach(function (row) {
        const stat = el("div", { class: "stat" });
        stat.appendChild(el("b", { text: row[0] }));
        stat.appendChild(el("span", { text: row[1] }));
        card.appendChild(stat);
      });
      pane.appendChild(card);
      actions.appendChild(button("btn", t("back"), function () { go(1, -1); }));
      actions.appendChild(button("btn primary", t("next"), function () { go(3, 1); }));
    }
    function renderOptions(pane, actions) {
      pane.appendChild(el("h1", { text: t("steps")[2] }));
      const card = el("div", { class: "card" });
      const field = el("label", { class: "field" });
      field.appendChild(el("span", { text: t("path") }));
      const input = el("input", { class: "text-input", id: "dest", type: "text", value: state.dest });
      input.addEventListener("input", function () { state.dest = input.value; });
      field.appendChild(input);
      card.appendChild(field);
      const toggles = el("div", { class: "toggles" });
      toggles.style.marginTop = "14px";
      [
        ["desktop", "desktop"],
        ["startMenu", "startMenu"],
        ["launcher", "launcher"],
        ["heretic", "heretic"]
      ].forEach(function (pair) {
        const key = pair[0];
        const row = el("div", { class: "toggle" });
        const copy = el("span", { text: t(pair[1]) });
        const sw = el("button", { class: "switch", type: "button", role: "switch", "aria-checked": state[key] ? "true" : "false", "aria-label": t(pair[1]) });
        sw.appendChild(el("i"));
        sw.addEventListener("click", function () { state[key] = !state[key]; render(); });
        row.appendChild(copy);
        row.appendChild(sw);
        toggles.appendChild(row);
      });
      card.appendChild(toggles);
      card.appendChild(el("p", { class: "note", text: t("hereticHelp") }));
      pane.appendChild(card);
      if (state.error) pane.appendChild(el("p", { class: "error", text: state.error }));
      actions.appendChild(button("btn", t("back"), function () { go(2, -1); }));
      actions.appendChild(button("btn primary", t("install"), startInstall));
    }
    function renderInstall(pane, actions) {
      pane.appendChild(el("h1", { text: t("steps")[3] }));
      const card = el("div", { class: "card" });
      const wrap = el("div", { class: "progress-wrap" });
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 120 120");
      svg.setAttribute("class", "ring");
      svg.setAttribute("aria-hidden", "true");
      const track = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      track.setAttribute("class", "track");
      track.setAttribute("cx", "60");
      track.setAttribute("cy", "60");
      track.setAttribute("r", "44");
      const value = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      value.setAttribute("id", "ring-value");
      value.setAttribute("class", "value");
      value.setAttribute("cx", "60");
      value.setAttribute("cy", "60");
      value.setAttribute("r", "44");
      value.style.strokeDasharray = String(RING);
      value.style.strokeDashoffset = String(RING * (1 - state.progress / 100));
      svg.appendChild(track);
      svg.appendChild(value);
      const meta = el("div");
      meta.appendChild(el("strong", { id: "progress-label", text: state.progress + "%" }));
      const noteText = state.destExists ? t("errDestExists") : localizeMessage(state.logs[state.logs.length - 1] || "");
      meta.appendChild(el("p", { id: "progress-note", class: "note", text: noteText }));
      wrap.appendChild(svg);
      wrap.appendChild(meta);
      card.appendChild(wrap);
      const logBtn = button("btn", state.logOpen ? t("hideLog") : t("showLog"), function () {
        state.logOpen = !state.logOpen;
        render();
      });
      logBtn.style.marginTop = "12px";
      card.appendChild(logBtn);
      const log = el("div", { id: "log", class: "log" + (state.logOpen ? " open" : "") });
      state.logs.forEach(function (line) {
        log.appendChild(el("div", { text: localizeMessage(line) }));
      });
      card.appendChild(log);
      if (state.error) card.appendChild(el("p", { class: "error", text: localizeMessage(state.error) }));
      pane.appendChild(card);
      if (state.destExists) {
        actions.appendChild(button("btn", t("choosePath"), function () {
          state.destExists = false;
          state.error = "";
          state.progress = 0;
          state.logs = [];
          go(3, -1);
        }));
        actions.appendChild(button("btn primary", t("uninstallContinue"), uninstallAndContinue));
        actions.appendChild(button("btn danger", t("cancel"), cancelInstall));
        return;
      }
      actions.appendChild(button("btn danger", t("cancel"), cancelInstall, state.cancelled || state.progress >= 100));
    }
    function renderDone(pane, actions) {
      pane.appendChild(el("h1", { text: t("doneTitle") }));
      const card = el("div", { class: "card done" });
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 64 64");
      svg.setAttribute("class", "check-svg");
      svg.setAttribute("aria-hidden", "true");
      const disc = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      disc.setAttribute("cx", "32");
      disc.setAttribute("cy", "32");
      disc.setAttribute("r", "28");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("class", "check-path " + (reduced ? "drawn" : "draw"));
      path.setAttribute("d", "M18 33 l8 8 l20-18");
      svg.appendChild(disc);
      svg.appendChild(path);
      const copy = el("div");
      copy.appendChild(el("p", { class: "lede", text: state.previewOnly ? t("previewNote") : t("doneBody") }));
      copy.appendChild(el("p", { class: "note", html: state.dest || "" }));
      card.appendChild(svg);
      card.appendChild(copy);
      pane.appendChild(card);
      actions.appendChild(button("btn primary", t("launch"), launchApp));
      actions.appendChild(button("btn", t("reveal"), revealApp));
    }
    function go(step, direction) {
      state.direction = direction;
      state.step = step;
      state.error = "";
      if (step === 2) refreshDiag();
      render();
    }
    async function refreshDiag() {
      const api = bridge();
      if (api && api.diagnostics) {
        try { state.diag = await api.diagnostics(); } catch (err) { state.diag = previewDiag(); }
      } else {
        state.diag = previewDiag();
      }
      if (!state.dest && api && api.defaults) {
        try {
          const defaults = await api.defaults();
          state.dest = defaults.dest || "";
        } catch (err) { state.dest = ""; }
      }
      if (state.step === 2 || state.step === 3) render();
    }
    function startInstall() {
      state.error = "";
      state.cancelled = false;
      state.destExists = false;
      state.previewOnly = false;
      state.logs = [];
      state.progress = 0;
      const api = bridge();
      if (!api || !api.begin_install) {
        runPreview();
        return;
      }
      state.step = 4;
      state.direction = 1;
      render();
      api.begin_install({
        dest: state.dest,
        desktop: state.desktop,
        start_menu: state.startMenu,
        app_launcher: state.launcher,
        heretic_llm: state.heretic,
        accept_license: state.accepted
      }).then(function (result) {
        if (result && result.error_code === "dest_exists") {
          state.destExists = true;
          state.error = t("errDestExists");
          state.progress = 0;
          state.logs = [];
          state.step = 4;
          state.direction = 1;
          render();
          return;
        }
        if (!result || result.ok === false) {
          state.error = localizeMessage((result && result.error) || t("needLicense"));
          state.progress = 0;
          state.step = 3;
          render();
          return;
        }
        pollReal();
      });
    }
    function uninstallAndContinue() {
      const api = bridge();
      if (!api || !api.uninstall_existing) {
        state.error = t("errDestExists");
        render();
        return;
      }
      api.uninstall_existing({ dest: state.dest }).then(function (result) {
        if (!result || result.ok === false) {
          state.error = localizeMessage((result && result.error) || t("errNoManifest"));
          state.progress = 0;
          render();
          return;
        }
        state.destExists = false;
        state.error = "";
        startInstall();
      });
    }
    function pollReal() {
      const api = bridge();
      if (!api) return;
      api.poll().then(function (status) {
        state.progress = Number(status.progress) || 0;
        state.logs = status.log || [];
        state.dest = status.dest || state.dest;
        if (status.done) {
          state.step = 5;
          state.direction = 1;
          render();
          return;
        }
        if (status.cancelled) {
          state.cancelled = true;
          state.destExists = false;
          state.error = localizeMessage(status.error || t("cancelled"));
          state.progress = 0;
          render();
          return;
        }
        if (status.error) {
          state.error = localizeMessage(status.error);
          state.destExists = status.error_code === "dest_exists" || status.phase === "exists";
          state.progress = 0;
          if (state.destExists) state.logs = [];
          render();
          return;
        }
        if (state.step === 4) {
          const ring = document.getElementById("ring-value");
          const label = document.getElementById("progress-label");
          if (ring) ring.style.strokeDashoffset = String(RING * (1 - state.progress / 100));
          if (label) label.textContent = state.progress + "%";
          const note = document.getElementById("progress-note");
          if (note) note.textContent = localizeMessage(state.logs[state.logs.length - 1] || "");
          const log = document.getElementById("log");
          if (log) {
            log.textContent = "";
            state.logs.forEach(function (line) { log.appendChild(el("div", { text: localizeMessage(line) })); });
          }
        }
        timer = window.setTimeout(pollReal, 200);
      });
    }
    function runPreview() {
      const phases = [
        [15, t("phaseDeps")],
        [42, t("phaseCopy")],
        [74, t("phaseHash")],
        [100, t("phaseShortcut")]
      ];
      let index = 0;
      state.step = 4;
      state.direction = 1;
      const tick = function () {
        if (state.cancelled) return;
        const phase = phases[index];
        state.progress = phase[0];
        state.logs.push(phase[1]);
        if (phase[0] === 100) {
          state.previewOnly = true;
          state.step = 5;
          state.direction = 1;
          render();
          return;
        }
        render();
        index += 1;
        timer = window.setTimeout(tick, reduced ? 0 : 320);
      };
      tick();
    }
    function cancelInstall() {
      state.cancelled = true;
      if (timer) window.clearTimeout(timer);
      const api = bridge();
      if (api && api.cancel) api.cancel();
      state.error = t("cancelled");
      render();
    }
    function launchApp() {
      const api = bridge();
      if (state.previewOnly || !api || !api.launch) {
        state.error = t("previewNote");
        render();
        return;
      }
      api.launch();
    }
    function revealApp() {
      const api = bridge();
      if (state.previewOnly || !api || !api.reveal) {
        state.error = t("previewNote");
        render();
        return;
      }
      api.reveal();
    }
    document.getElementById("win-min").addEventListener("click", function () {
      const api = bridge();
      if (api && api.minimize) api.minimize();
    });
    document.getElementById("win-max").addEventListener("click", function () {
      const api = bridge();
      const button = document.getElementById("win-max");
      if (api && api.toggle_maximize) {
        api.toggle_maximize().then(function (maximized) {
          button.textContent = maximized ? "❐" : "□";
        });
        return;
      }
      const next = button.textContent === "□" ? "❐" : "□";
      button.textContent = next;
    });
    document.getElementById("win-close").addEventListener("click", function () {
      const api = bridge();
      if (api && api.close) api.close();
      else window.close();
    });
    document.getElementById("mac-min").addEventListener("click", function () {
      const api = bridge();
      if (api && api.minimize) api.minimize();
    });
    document.getElementById("mac-zoom").addEventListener("click", function () {
      const api = bridge();
      if (api && api.toggle_maximize) api.toggle_maximize();
    });
    document.getElementById("mac-close").addEventListener("click", function () {
      const api = bridge();
      if (api && api.close) api.close();
      else window.close();
    });
    window.addEventListener("pywebviewready", function () {
      state.connected = true;
      refreshDiag();
      applyLocale(state.lang).then(render);
    });
    applyTheme(state.theme);
    applyLocale(state.lang).then(function () {
      render();
      document.documentElement.dataset.i18nReady = "1";
    });
