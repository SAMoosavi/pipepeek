#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/package/pipepeek-linux-x86_64/shell" "$tmp/bin"
cp "$root/shell/"pipepeek.* "$tmp/package/pipepeek-linux-x86_64/shell/"
printf '#!/bin/sh\necho fake\n' > "$tmp/package/pipepeek-linux-x86_64/pipepeek"
chmod +x "$tmp/package/pipepeek-linux-x86_64/pipepeek"
tar -C "$tmp/package" -czf "$tmp/release.tar.gz" pipepeek-linux-x86_64

cat > "$tmp/bin/curl" <<'SH'
#!/bin/sh
for arg do dest=$arg; done
cp "$FAKE_RELEASE" "$dest"
SH
chmod +x "$tmp/bin/curl"

run_installer() {
    FAKE_RELEASE="$tmp/release.tar.gz" HOME="$1" XDG_CONFIG_HOME="$1/.config" SHELL="$2" \
        PATH="$tmp/bin:$PATH" bash "$root/install.sh"
}

for shell in bash zsh fish nu; do
    home="$tmp/home-$shell"
    mkdir -p "$home"
    run_installer "$home" "/usr/bin/$shell" >/dev/null
    test -x "$home/.local/bin/pipepeek"
    test -f "$home/.local/share/pipepeek/shell/pipepeek.$shell"
    case "$shell" in
        bash) rc="$home/.bashrc" ;;
        zsh) rc="$home/.zshrc" ;;
        fish) rc="$home/.config/fish/config.fish" ;;
        nu) rc="$home/.config/nushell/config.nu" ;;
    esac
    line="source \"$home/.local/share/pipepeek/shell/pipepeek.$shell\""
    grep -Fqx "$line" "$rc"
    run_installer "$home" "/usr/bin/$shell" >/dev/null
    test "$(grep -Fxc "$line" "$rc")" -eq 1
done

home="$tmp/home-unsupported"
mkdir -p "$home"
run_installer "$home" /bin/dash 2>"$tmp/warning" >/dev/null
grep -q "unsupported SHELL" "$tmp/warning"
test -x "$home/.local/bin/pipepeek"

echo "Installer tests passed"
