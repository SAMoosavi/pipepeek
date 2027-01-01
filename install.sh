#!/usr/bin/env bash
set -euo pipefail

repo="SAMoosavi/pipepeek"
archive_url="https://github.com/$repo/releases/latest/download/pipepeek-linux-x86_64.tar.gz"
install_dir="$HOME/.local/bin"
share_dir="$HOME/.local/share/pipepeek"

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) ;;
    *)
        echo "pipepeek: only Linux x86-64 binaries are published" >&2
        exit 1
        ;;
esac

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$archive_url" -o "$tmp/pipepeek.tar.gz"
elif command -v wget >/dev/null 2>&1; then
    wget -qO "$tmp/pipepeek.tar.gz" "$archive_url"
else
    echo "pipepeek: curl or wget is required" >&2
    exit 1
fi

tar -xzf "$tmp/pipepeek.tar.gz" -C "$tmp"
mkdir -p "$install_dir" "$share_dir/shell"
install -m 0755 "$tmp/pipepeek-linux-x86_64/pipepeek" "$install_dir/pipepeek"
install -m 0644 "$tmp/pipepeek-linux-x86_64/shell/"pipepeek.* "$share_dir/shell/"

shell=${SHELL:-}
rc=""
source_line=""
case "${shell##*/}" in
    bash)
        rc="$HOME/.bashrc"
        source_line="source \"$share_dir/shell/pipepeek.bash\""
        ;;
    zsh)
        rc="$HOME/.zshrc"
        source_line="source \"$share_dir/shell/pipepeek.zsh\""
        ;;
    fish)
        rc="${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish"
        source_line="source \"$share_dir/shell/pipepeek.fish\""
        ;;
    nu)
        rc="${XDG_CONFIG_HOME:-$HOME/.config}/nushell/config.nu"
        source_line="source \"$share_dir/shell/pipepeek.nu\""
        ;;
    *)
        echo "pipepeek: unsupported SHELL '$shell'; shell integration not enabled" >&2
        ;;
esac

if [[ -n $rc ]]; then
    mkdir -p "$(dirname "$rc")"
    if ! grep -Fqx "$source_line" "$rc" 2>/dev/null; then
        if [[ -s $rc && -n $(tail -c 1 "$rc") ]]; then
            printf '\n' >> "$rc"
        fi
        printf '%s\n' "$source_line" >> "$rc"
    fi
    echo "Enabled Pipepeek shell integration in $rc"
fi

echo "Installed pipepeek to $install_dir/pipepeek"
case ":$PATH:" in
    *":$install_dir:"*) ;;
    *) echo "Add $install_dir to PATH, then restart your shell." ;;
esac
