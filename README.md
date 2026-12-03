# dev-site — сайт розробника

Публічний сайт **https://diadiasierozha.github.io/**, розміщений на GitHub Pages (репозиторій `diadiaSierozha/diadiaSierozha.github.io`).

Навіщо він:
- `audiobooks/catalog.json` — каталог книг для додатка «Мої аудіокниги». Ця адреса вшита в додаток.
- Пізніше тут будуть `version.json` для самооновлення, сторінки завантаження наших додатків і `.apk`.

## Як оновити каталог
1. У папці `..\audiobook-player` запустити:
   ```powershell
   tools\.venv\Scripts\python.exe tools\build_catalog.py
   ```
2. Скопіювати `catalog\catalog.json` у `dev-site\audiobooks\`.
3. Відправити зміни на GitHub (з папки `dev-site`):
   ```powershell
   git add -A; git commit -m "Оновлено каталог"; git push
   ```
Сайт оновлюється сам приблизно за 1 хвилину.

## Важливо
Усе тут **публічне**. Не класти сюди паролі, ключі й особисті файли.
