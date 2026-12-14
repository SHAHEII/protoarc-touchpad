{
  description = "ProtoArc Touchpad — pair and configure the ProtoArc T1 Plus on Linux";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.05";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = fn: nixpkgs.lib.genAttrs systems (system: fn (import nixpkgs { inherit system; }));
    in
    {
      packages = forAll (pkgs:
        let
          python = pkgs.python3;
          app = python.pkgs.buildPythonApplication {
            pname = "protoarc-touchpad";
            version = "0.1.0";
            src = ./.;
            pyproject = true;
            build-system = [ python.pkgs.setuptools ];
            dependencies = [ python.pkgs.pyside6 ];
            nativeBuildInputs = [ pkgs.qt6.wrapQtAppsHook ];
            buildInputs = [ pkgs.qt6.qtbase pkgs.libXi pkgs.udev ];
            dontWrapQtApps = false;
            postInstall = ''
              install -Dm644 src/protoarc_touchpad/data/applications/io.github.shaheii.ProtoArcTouchpad.desktop \
                $out/share/applications/io.github.shaheii.ProtoArcTouchpad.desktop
              install -Dm644 src/protoarc_touchpad/data/icons/hicolor/scalable/apps/io.github.shaheii.ProtoArcTouchpad.svg \
                $out/share/icons/hicolor/scalable/apps/io.github.shaheii.ProtoArcTouchpad.svg
              install -Dm644 src/protoarc_touchpad/data/udev/99-protoarc-t1plus.rules \
                $out/lib/udev/rules.d/99-protoarc-t1plus.rules
              install -Dm644 src/protoarc_touchpad/data/hwdb/99-protoarc-t1plus.hwdb \
                $out/lib/udev/hwdb.d/99-protoarc-t1plus.hwdb
              install -Dm644 src/protoarc_touchpad/data/modules-load.d/protoarc-uhid.conf \
                $out/lib/modules-load.d/protoarc-uhid.conf
              install -Dm644 src/protoarc_touchpad/data/systemd/protoarc-touchpad.service \
                $out/lib/systemd/user/protoarc-touchpad.service
            '';
            preFixup = ''
              qtWrapperArgs+=(
                --prefix LD_LIBRARY_PATH : ${pkgs.lib.makeLibraryPath [ pkgs.libXi pkgs.udev ]}
              )
            '';
          };
        in
        {
          default = app;
          protoarc-touchpad = app;
        }
      );

      # NixOS does not use the pkexec installer. Enable the module instead:
      #   hardware.protoarc-t1plus.enable = true;
      nixosModules.default = { config, lib, ... }:
        let
          cfg = config.hardware.protoarc-t1plus;
        in
        {
          options.hardware.protoarc-t1plus.enable = lib.mkEnableOption
            "udev rules and the uhid module for the ProtoArc T1 Plus touchpad";
          config = lib.mkIf cfg.enable {
            boot.kernelModules = [ "uhid" ];
            services.udev.extraRules = lib.mkAfter (builtins.readFile ./src/protoarc_touchpad/data/udev/99-protoarc-t1plus.rules);
            environment.etc."udev/hwdb.d/99-protoarc-t1plus.hwdb".text =
              builtins.readFile ./src/protoarc_touchpad/data/hwdb/99-protoarc-t1plus.hwdb;
          };
        };
    };
}
