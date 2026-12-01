#!/data/data/com.termux/files/usr/bin/bash
set -e

git config --global user.name "foolyou276-debug"
git config --global user.email "foolyou276@gmail.com"

git init -b main
git add .
git commit -m "Windows 11 RX v1.0 — Dimensity 7050 ARMv8.2-A Native C++/Kotlin Build"

gh repo create foolyou276-debug/windows-11-rx --public --source=. --remote=origin --push || {
    git remote set-url origin https://github.com/foolyou276-debug/windows-11-rx.git
    git push -u origin main --force
}

echo "Waiting for GitHub Actions APK build..."
sleep 6
RUN_ID=$(gh run list -R foolyou276-debug/windows-11-rx --limit 1 --json databaseId -q '.[0].databaseId')
gh run watch "$RUN_ID" -R foolyou276-debug/windows-11-rx

mkdir -p /sdcard/Download/Windows11-RX
gh run download "$RUN_ID" -R foolyou276-debug/windows-11-rx -D /sdcard/Download/Windows11-RX
echo "APK downloaded to /sdcard/Download/Windows11-RX/"
