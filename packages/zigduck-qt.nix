{
  lib,
  pkgs,
  ...
}: let
  src = ./zigduck-qt;
  name = "zigduck-qt";
  version = "0.1.1";
  desc = "Zigduck desktop application";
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
  ];

  dependencies = with pkgs.python3.pkgs; [
    pyside6
    qasync
  ];

  buildInputs = [
    pkgs.qt6.qtbase
    pkgs.qt6.qtwayland
  ];

  postInstall = ''
    site="$out/${pkgs.python3.sitePackages}"
    mkdir -p "$site/zigduck_qt"
    cp -rv zigduck_qt/icons "$site/zigduck_qt/"
  '';

  doCheck = false;

  meta = with lib; {
    description = desc;
    license = licenses.mit;
    maintainers = [ "QuackHack-McBlindy" ];
    mainProgram = "zigduck-qt";
    
  };}
