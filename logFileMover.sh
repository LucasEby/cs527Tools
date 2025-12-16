#!/bin/bash

VM_USER="leby2"
VM_HOST="fa25-cs527-041.cs.illinois.edu"
SSH_KEY="~/.ssh/illinois_vm_key"
VM_SUBDIR="pulsar"
SKIP_LATEST=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skipLatest)
      SKIP_LATEST=true
      shift
      ;;
    --subDir)
      VM_SUBDIR="$2"
      shift 2
      ;;
    *)
      echo "Unknown argument: $1"
      echo "Usage: $0 [--skipLatest] [--subDir <remote/subdir>]"
      exit 1
      ;;
  esac
done

LOCAL_DIR="$HOME/cs527Tools/logs/$VM_SUBDIR"

mkdir -p "$LOCAL_DIR"

remote_cmd='cd "$HOME/'"$VM_SUBDIR"'" && ls -1t *.txt 2>/dev/null'
remote_files=$(ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no \
  "${VM_USER}@${VM_HOST}" "$remote_cmd")

if [ -z "$remote_files" ]; then
  echo "No .txt files found on VM in \$HOME/$VM_SUBDIR"
  exit 0
fi

i=0
echo "$remote_files" | while IFS= read -r file; do
  if [ $i -eq 0 ] && [ "$SKIP_LATEST" = true ]; then
    echo "Skipping newest file on VM (still being written): $file"
  else
    base_no_ext="${file%.txt}"
    local_log_path="${LOCAL_DIR}/${base_no_ext}.log"

    echo "Downloading $file -> $(basename "$local_log_path") ..."
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no \
      "${VM_USER}@${VM_HOST}:~/${VM_SUBDIR}/${file}" "$local_log_path"
  fi
  i=$((i+1))
done

echo "Done."
