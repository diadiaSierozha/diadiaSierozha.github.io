# dev-site — сайт розробника

Публічний сайт **https://diadiasierozha.github.io/**, розміщений на GitHub Pages (репозиторій `diadiaSierozha/diadiaSierozha.github.io`).

Навіщо він:
- `audiobooks/catalog.json` — каталог книг для додатка «Мої аудіокниги». Ця адреса вшита в додаток.
- `audiobooks/version.json`, `timetracker/version.json` — самооновлення додатків (додаток порівнює `versionCode` зі своїм).
- `index.html` — сторінка «Наші додатки» з посиланнями на APK. Самі APK лежать у GitHub Releases з тегом `<app>-v<версія>`.

## Як оновити каталог
1. У папці `..\audiobook-player` запустити:
   ```powershell
   tools\.venv\Scripts\python.exe tools\build_catalog.py
   ```
2. Скопіювати `catalog\catalog.json` у `dev-site\audiobooks\`.
3. Відправити зміни на GitHub (з папки `dev-site`):
   ```powershell
   git add -A; git commit -m "Оновлено каталог"; git -c credential.helper= -c "credential.helper=!gh auth git-credential" push
   ```
   (вхід на GitHub береться з `gh`; Git і gh лежать у `C:\Program Files\Git\cmd` і `C:\Program Files\GitHub CLI`)
Сайт оновлюється сам приблизно за 1 хвилину.

## Важливо
Усе тут **публічне**. Не класти сюди паролі, ключі й особисті файли.
