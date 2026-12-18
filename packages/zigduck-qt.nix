{
  lib,
  pkgs,
  ...
}: let
  src = ./zigduck-qt;
  name = "zigduck-qt";
  version = "0.1.2";
  desc = "Zigduck smart home desktop application";
  icon = ./../static/icons/zigduck.png;
in
pkgs.python3.pkgs.buildPythonApplication {
  pname = name;
  inherit version;
  src = src;
  format = "pyproject";

  build-system = with pkgs.python3.pkgs; [
    hatchling
  ];

  nativeBuildInputs = [
    pkgs.qt6.wrapQtAppsHook
    pkgs.copyDesktopItems
  ];

  dependencies = with pkgs.python3.pkgs; [
    pyside6
    qasync
  ];

  buildInputs = [
    pkgs.qt6.qtbase
    pkgs.qt6.qtwayland
  ];

  desktopItems = [
    (pkgs.makeDesktopItem {
      name           = "Zigduck";
      desktopName    = "Zigduck";
      comment        = desc;
      icon           = "zigduck";
      exec           = "zigduck-qt";
      startupWMClass = "com.quackhack-mcblindy.zigduck";
      terminal       = false;
      categories     = [ "Utility" ];
    })
  ];
  

  

  postInstall = ''
    site="$out/${pkgs.python3.sitePackages}"
    mkdir -p "$site/zigduck_qt"
    cp -rv zigduck_qt/icons "$site/zigduck_qt/"
    install -Dm644 ${icon} "$out/share/icons/hicolor/256x256/apps/zigduck.png"
  '';

  doCheck = false;

  meta = with lib; {
    description = desc;
    license = licenses.mit;
    maintainers = [ "QuackHack-McBlindy" ];
    mainProgram = "zigduck-qt";
    
  };}
