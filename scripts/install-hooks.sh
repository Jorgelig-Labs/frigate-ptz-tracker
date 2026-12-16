#!/usr/bin/env sh
# Instala (opcional) un hook pre-commit que corre scripts/secret_scan.py --staged.
# Uso:  sh scripts/install-hooks.sh         # instala
#       sh scripts/install-hooks.sh --remove
# Un commit con hallazgos se aborta; revisa con `python3 scripts/secret_scan.py --staged`.
# Requiere private-terms.txt (gitignored) en la raiz para los terminos privados locales.
set -eu
ROOT="$(git rev-parse --show-toplevel)"
HOOK="$ROOT/.git/hooks/pre-commit"
if [ "${1:-}" = "--remove" ]; then rm -f "$HOOK"; echo "hook eliminado"; exit 0; fi
if [ -e "$HOOK" ] && ! grep -q secret_scan "$HOOK"; then
  echo "ya existe un pre-commit ajeno: $HOOK (no se sobrescribe)" >&2; exit 1
fi
cat > "$HOOK" <<'EOF'
#!/usr/bin/env sh
exec python3 "$(git rev-parse --show-toplevel)/scripts/secret_scan.py" --staged
EOF
chmod +x "$HOOK"
echo "hook instalado: $HOOK"
