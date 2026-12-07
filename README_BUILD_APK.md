# TPS 2027 小米 14 Ultra 免安裝 Android Studio 雲端一鍵打包 APK 指南

## 最快方式：GitHub Actions 自動雲端打包（免裝任何開發工具！）
1. 在你的 GitHub (`shawnhu26`) 建立一個新倉庫（例：`tps-2027-app`，設為 Private 或 Public 皆可）。
2. 解壓本壓縮檔，將資料夾內**所有檔案（含 `.github` 資料夾）**上傳／推播到 `main` 分支。
3. 點擊 GitHub 倉庫上方的 **Actions** 分頁，等待約 3 分鐘跑完 **Build TPS 2027 Android APK**。
4. 點進該次執行紀錄，在最下方 **Artifacts** 直接下載 **`TPS-2027-v0.0.1-APK`**，解壓取得 `app-debug.apk` 傳到小米 14 Ultra 直接安裝即可！

## 備選方式：本機 Android Studio 打包
```bash
npm install
npx cap add android
python3 scripts/patch_android.py
npx cap sync android
npx cap open android
```
於 Android Studio 點選 **Build → Build APK(s)** 即可產出 APK。

## 小米 14 Ultra 端開啟 Zepp Life 授權
1. 開啟 **Zepp Life** → 我的 → 新增帳號 / 第三方帳號 → 授權寫入 **Health Connect（健康連結）**（勾選睡眠、步數、心率）。
2. 安裝 APK 後開啟 TPS 2027 → 「健康」分頁 → 點「授權並同步手環」，即可直接取得睡眠、步數與心率！
