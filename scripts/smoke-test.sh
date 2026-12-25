#!/usr/bin/env bash
# Yayındaki API'nin denetimi: bütün illerin haritası ve her ilden bir yerleşim açılıyor mu?
#
#   scripts/smoke-test.sh http://127.0.0.1:18080
#
# 200 dönmeyen adresler listelenir ve betik 1 ile çıkar. bash ve curl yeterlidir.
set -u

if [ $# -ne 1 ]; then
  echo "Kullanım: $0 <api-adresi>" >&2
  exit 2
fi

api="${1%/}/api/v1"
body=$(mktemp)
trap 'rm -f "$body"' EXIT
checked=0
failed=0

# Yanıtı $body dosyasına yazar.
check() {
  local code
  code=$(curl -s -m 30 -o "$body" -w '%{http_code}' "$api$1")
  checked=$((checked + 1))
  [ "$code" = 200 ] && return 0
  failed=$((failed + 1))
  echo "$code  $api$1"
  return 1
}

for path in /system/status /data-dates /risk-rules /provinces/overview '/places?q=merkez'; do
  check "$path"
done

provinces=""
if check /provinces; then
  provinces=$(grep -o '"slug":"[^"]*"' "$body" | cut -d '"' -f 4)
  if [ -z "$provinces" ]; then
    echo "Hiç il yok: veri yüklenmemiş."
    failed=$((failed + 1))
  fi
fi

for province in $provinces; do
  check "/provinces/$province/map" || continue
  first=$(sed 's/.*"settlements":\[{//; s/}.*//' "$body")
  district=$(printf '%s' "$first" | sed 's/.*"districtSlug":"\([^"]*\)".*/\1/')
  settlement=$(printf '%s' "$first" | sed 's/.*"slug":"\([^"]*\)".*/\1/')
  check "/settlements/$province/$district/$settlement"
done

echo "Denetlenen adres: $checked, sorunlu: $failed"
[ "$failed" -eq 0 ]
