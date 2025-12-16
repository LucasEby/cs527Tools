VM_USER="leby2"
VM_HOST="fa25-cs527-041.cs.illinois.edu"
SSH_KEY="~/.ssh/illinois_vm_key"
VM_SUBDIR="pulsar"
DRY_RUN=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --subDir)
      VM_SUBDIR="$2"
      shift 2
      ;;
    *)
      echo "Unknown argument: $1"
      echo "Usage: $0 [--subDir <remote/subdir>]"
      exit 1
      ;;
  esac
done

LOCAL_DEST="nondexLogs/$VM_SUBDIR"
REMOTE_REPO="~/${VM_SUBDIR}"

remote_find_cmd='cd "$HOME/'"$VM_SUBDIR"'" && find . -type d -name .nondex 2>/dev/null'
nondex_dirs=$(ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no \
  "${VM_USER}@${VM_HOST}" "$remote_find_cmd")

if [ -z "$nondex_dirs" ]; then
  echo "No .nondex directories found on VM in $REMOTE_REPO on the VM."
  exit 0
fi

echo "Found these .nondex directories on the VM:"
echo "$nondex_dirs"
echo

mkdir -p "$LOCAL_DEST"

ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no \
  "${VM_USER}@${VM_HOST}" \
  "cd \"\$HOME/$VM_SUBDIR\" && find . -type d -name .nondex 2>/dev/null" \
| while IFS= read -r rel_path; do
    echo "Syncing $rel_path ..."

    if [ "$DRY_RUN" = false ]; then
      ssh -n -i "$SSH_KEY" -o StrictHostKeyChecking=no \
        "${VM_USER}@${VM_HOST}" \
        "cd \"\$HOME/$VM_SUBDIR\" && tar cf - \"${rel_path#./}\"" \
        | (cd "$LOCAL_DEST" && tar xf -)
    else
        echo "DRY RUN: would sync $rel_path"
    fi
  done

echo "Done syncing .nondex directories to $LOCAL_DEST"