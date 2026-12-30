#!/usr/bin/env bash
# Read-only check of a computer for Linux. Run from an Ubuntu live USB before the wipe, or after install:
#   sudo bash readiness.sh
# It reads /proc and /sys and, if present, smartctl, lsblk and dmidecode. It writes nothing,
# changes no setting and contacts nothing. Serial numbers, addresses, disk labels and the host
# name are never printed. Interface names are left out because some contain a hardware address.
# Without root or a tool, that reading is reported as unknown.
R="${READINESS_ROOT:-}"
shopt -s nullglob
notes=()

flag() { notes+=("$1"); }
get() { local v=""; { IFS= read -r v < "$R$1"; } 2>/dev/null; v="${v%"${v##*[![:space:]]}"}"; printf '%s' "${v:-$2}"; }
have() { command -v "$1" >/dev/null 2>&1; }

echo "Computer readiness, read-only"
echo "Model: $(get /sys/class/dmi/id/sys_vendor unknown) $(get /sys/class/dmi/id/product_name "") $(get /sys/class/dmi/id/product_version "")"
echo "Firmware date: $(get /sys/class/dmi/id/bios_date unknown)"
if [ -d "$R/sys/firmware/efi" ]; then echo "Started in: UEFI mode"; else echo "Started in: legacy BIOS mode, or unknown"; fi

# Processor
cpu=unknown flags="" threads=0 phys=0
declare -A cores=()
while IFS=: read -r key value; do
  key="${key%"${key##*[![:space:]]}"}"; value="${value# }"
  case "$key" in
    processor) threads=$((threads+1));;
    "model name") cpu="$value";;
    "physical id") phys="$value";;
    "core id") cores["$phys-$value"]=1;;
    flags) flags=" $value ";;
  esac
done < <({ while IFS= read -r l; do echo "$l"; done < "$R/proc/cpuinfo"; } 2>/dev/null)
echo; echo "Processor: $cpu, ${#cores[@]} cores, $threads threads"
if [ -z "$flags" ]; then echo "64-bit: unknown"
elif [[ "$flags" == *" lm "* ]]; then echo "64-bit: yes"
else echo "64-bit: no"; flag "RULED OUT: 32-bit processor"; fi

# Memory. The kernel reports a little less than the installed amount.
kb=0
while read -r key value _; do [ "$key" = MemTotal: ] && kb=$value; done < <({ while IFS= read -r l; do echo "$l"; done < "$R/proc/meminfo"; } 2>/dev/null)
gb=$(( (kb + 700000) / 1048576 ))
if [ "$kb" -eq 0 ]; then echo "Memory: unknown"
else
  echo "Memory: $gb GB"
  if [ "$gb" -lt 4 ]; then flag "RULED OUT: only $gb GB of memory, unless it can be upgraded"
  elif [ "$gb" -lt 8 ]; then flag "CHECK: $gb GB of memory. 8 GB is the target. See the table in SETUP.md for what fits in less"; fi
fi
used=0 empty=0 soldered=0 max=""
if have dmidecode; then
  while IFS= read -r line; do
    case "$line" in
      *"No Module Installed"*) empty=$((empty+1));;
      *"Maximum Capacity:"*) max="${line##*: }";;
      *"Form Factor: Row Of Chips"*) soldered=$((soldered+1));;
      *[[:space:]]"Size: "[0-9]*) used=$((used+1));;
    esac
  done < <(dmidecode -t memory 2>/dev/null)
fi
if [ $((used+empty)) -gt 0 ]; then echo "  Slots: $used used, $empty empty. Firmware says up to ${max:-unknown}. Soldered parts: $soldered"
else echo "  Slots: unknown. Needs root and dmidecode"; fi

# Disks
echo; echo "Disks:"
found=0
for d in "$R"/sys/block/*; do
  name="${d##*/}"
  case "$name" in loop*|ram*|zram*|sr*|fd*|dm-*|md*|nbd*) continue;; esac
  sectors="$(get "/sys/block/$name/size" 0)"
  [ "$sectors" -gt 0 ] 2>/dev/null || continue
  found=$((found+1))
  kind=SSD; [ "$(get "/sys/block/$name/queue/rotational" 0)" = 1 ] && kind="hard drive"
  where=internal; real="$(cd -P "$d" 2>/dev/null && pwd)"
  if [ "$(get "/sys/block/$name/removable" 0)" = 1 ] || [[ "$real" == */usb* ]]; then where="USB or removable, probably the installer"; fi
  echo "  $name: $(get "/sys/block/$name/device/model" "unknown model"), $((sectors * 512 / 1000000000)) GB $kind, $where"
  types=""
  if have lsblk; then
    while IFS= read -r t; do [ -n "$t" ] && [[ " $types " != *" $t "* ]] && types="$types $t"; done < <(lsblk -nro FSTYPE "/dev/$name" 2>/dev/null)
  fi
  [ -n "$types" ] && echo "    Existing contents:$types"
  [ "$where" = internal ] || continue
  [ -n "$types" ] && flag "CHECK: $name is not empty. Save its files and test the copy before any wipe"
  [[ "$types" == *BitLocker* ]] && flag "CHECK: $name uses BitLocker. Find the recovery key before changing firmware settings"
  [ "$kind" = "hard drive" ] && flag "CHECK: $name is a hard drive. An SSD is strongly preferred"
  [ $((sectors * 512 / 1000000000)) -lt 110 ] && flag "CHECK: $name is smaller than 120 GB"
  health="unknown" detail=""
  if have smartctl; then
    # -H and -A only read. "-n standby" avoids waking a sleeping disk.
    while IFS= read -r line; do
      set -f; set -- $line; set +f
      last="${!#}"
      case "$line" in
        *"self-assessment test result: PASSED"*|*"SMART Health Status: OK"*) health=passed;;
        *"self-assessment test result:"*|*"SMART Health Status:"*) health=FAILED;;
        "Percentage Used:"*) detail="$detail, $last used"; [ "${last%\%}" -gt 80 ] 2>/dev/null && flag "CHECK: $name is worn, $last used";;
        "Media and Data Integrity Errors:"*) [ "$last" != 0 ] && flag "CHECK: $name reports $last media errors";;
        "Power On Hours:"*) detail="$detail, $last hours on";;
        *Power_On_Hours*) detail="$detail, ${10} hours on";;
        *Reallocated_Sector_Ct*) [ "${10}" != 0 ] && flag "CHECK: $name has ${10} reallocated sectors";;
        *Current_Pending_Sector*|*Offline_Uncorrectable*) [ "${10}" != 0 ] && flag "CHECK: $name has ${10} unreadable sectors";;
      esac
    done < <(smartctl -n standby -H -A "/dev/$name" 2>/dev/null)
  fi
  echo "    SMART health $health$detail"
  [ "$health" = FAILED ] && flag "RULED OUT: disk $name reports failing health. Replace it first"
  [ "$health" = unknown ] && flag "CHECK: $name health unknown. Run as root with smartmontools installed"
done
[ "$found" -eq 0 ] && { echo "  none found, or unknown"; flag "CHECK: No disk found"; }

# Network. Interface names stay out of the report.
echo; echo "Network:"
wired=0
for n in "$R"/sys/class/net/*; do
  name="${n##*/}"
  [ -e "$n/device" ] || continue
  driver=unknown
  while IFS='=' read -r k v; do [ "$k" = DRIVER ] && driver="$v"; done < <({ while IFS= read -r l; do echo "$l"; done < "$n/device/uevent"; } 2>/dev/null)
  if [ -d "$n/wireless" ] || [ -d "$n/phy80211" ]; then echo "  Wi-Fi: present, driver $driver"; continue; fi
  [ "$(get "/sys/class/net/$name/type" 1)" = 1 ] || continue
  wired=$((wired+1))
  case "$(get "/sys/class/net/$name/carrier" unknown)" in
    1) speed="$(get "/sys/class/net/$name/speed" unknown)"
       if [ "$speed" -gt 0 ] 2>/dev/null; then link="cable connected, $speed Mb/s"; else speed=unknown; link="cable connected, speed unknown"; fi
       [ "$speed" -lt 1000 ] 2>/dev/null && flag "CHECK: Ethernet linked at only $speed Mb/s. Try another cable or port";;
    0) link="no cable detected";;
    *) link="cable state unknown, the interface is off";;
  esac
  echo "  Ethernet $wired: driver $driver, $link"
done
[ "$wired" -eq 0 ] && { echo "  Ethernet: none found"; flag "CHECK: No Ethernet found. Plug in the USB adapter you plan to use and run this again"; }

# Battery and charger
echo; batteries=0
for p in "$R"/sys/class/power_supply/*; do
  name="${p##*/}"; path="/sys/class/power_supply/$name"
  case "$(get "$path/type" "")" in
    Battery)
      [ "$(get "$path/scope" System)" = Device ] && continue
      batteries=$((batteries+1))
      full="$(get "$path/energy_full" "$(get "$path/charge_full" 0)")"
      design="$(get "$path/energy_full_design" "$(get "$path/charge_full_design" 0)")"
      if [ "$design" -gt 0 ] 2>/dev/null; then
        share=$((full * 100 / design)); text="holds $share% of its original charge"
        [ "$share" -lt 40 ] && flag "CHECK: The battery is weak ($share%). It will not cover a power cut for long"
      else text="condition unknown"; fi
      echo "Battery: $text, $(get "$path/cycle_count" unknown) cycles, $(get "$path/status" "status unknown")";;
    Mains) if [ "$(get "$path/online" 0)" = 1 ]; then echo "Charger: connected"; else echo "Charger: not detected"; fi;;
  esac
done
[ "$batteries" -eq 0 ] && echo "Battery: none found"
echo "  This script cannot see swelling. Look at the case and trackpad yourself."

# Temperature
hot=0
for t in "$R"/sys/class/thermal/thermal_zone*/temp "$R"/sys/class/hwmon/hwmon*/temp*_input; do
  v="$(get "${t#"$R"}" 0)"; [ "$v" -gt "$hot" ] 2>/dev/null && [ "$v" -lt 130000 ] && hot=$v
done
if [ "$hot" -gt 0 ]; then
  echo "Hottest sensor: $((hot/1000)) C"
  [ "$hot" -ge 85000 ] && flag "CHECK: $((hot/1000)) C is hot. Clean the fan and test again"
else echo "Temperature: unknown"; fi

echo; echo "Result:"
if [ "${#notes[@]}" -eq 0 ]; then echo "  Nothing ruled this computer out. Finish the checks in the table in SETUP.md."
else for n in "${notes[@]}"; do echo "  $n"; done; fi
exit 0
