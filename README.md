# Тэнгэр Трайвэл вэб сайт

Аяллын жагсаалт (Supabase), «AI туслах» чат (OpenAI), админ хэсэгтэй вэб сайт.
Зөвхөн Python-ий стандарт сан ашигладаг: нэмэлт сан суулгах шаардлагагүй.

## Өөрийн компьютер дээр ажиллуулах

1. `.env.example` файлыг хуулж `.env` гэж нэрлээд утгуудаа бөглөнө.
2. Терминалд: `python3 server.py`
3. Хөтчөөр: http://localhost:3000 (админ: http://localhost:3000/admin)

### MSYS2 дээр SSL сертификатын алдаа гарвал

`CERTIFICATE_VERIFY_FAILED` алдаа гарвал, скриптийг ажиллуулах PowerShell цонхонд MSYS2-ийн CA сертификатын багцыг зааж өгнө:

```powershell
$env:SSL_CERT_FILE = "C:\msys64\usr\ssl\cert.pem"
python create_admin.py
```

Энэ тохиргоо зөвхөн тухайн PowerShell цонхонд үйлчилнэ. Сертификат шалгалтыг унтрааж болохгүй.

## Интернетэд байршуулах (deploy)

- Эхлүүлэх команд: `Procfile` дотор бий (`web: python server.py`).
- Сервер `PORT` хувьсагчийг автоматаар уншина.
- `.env` файл GitHub руу ордоггүй. Тиймээс платформын **Environment variables** хэсэгт дараах 4 утгыг нэмнэ:
  - `SUPABASE_URL`
  - `SUPABASE_ANON_KEY`: `sb_publishable_...` түлхүүр
  - `SUPABASE_SECRET_KEY`: `sb_secret_...` түлхүүр
  - `OPENAI_API_KEY`
  - `CHIMEGE_TOKEN`: яриаг текст болгох микрофоны үйлчилгээнд шаардлагатай (сонголтоор)

### Fly.io дээр байршуулах

Fly.io нь төслийн `Dockerfile`-оор серверийн image-ийг өөрөө бүтээнэ.

- **Build Command:** тусад нь бичихгүй; `Dockerfile`-ийн `FROM` болон `COPY` мөрүүд image-ийг бэлдэнэ.
- **Start Command:** `python server.py` (`Dockerfile`-ийн `CMD` мөр).
- Fly.io-ийн `PORT`-ыг сервер автоматаар ашиглаж, `0.0.0.0` дээр бүх хаягаас хүсэлт хүлээн авна.

Эхний удаа Fly.io CLI суулгаж, `fly auth login` гэж нэвтэрсний дараа төслийн хавтсанд:

```sh
fly launch --no-deploy
```

Асуултад хариулж аппын нэр болон бүсээ сонгоно. `fly launch`-ийн үүсгэсэн `fly.toml` файлыг хадгалсны дараа нууцуудыг Fly.io-д аюулгүйгээр тохируулна:

```sh
fly secrets set SUPABASE_URL="..." SUPABASE_ANON_KEY="..." SUPABASE_SECRET_KEY="..." OPENAI_API_KEY="..." CHIMEGE_TOKEN="..."
fly deploy
```

Нууц утгуудыг `fly secrets set`-ийн `...` хэсэгт өөрийн түлхүүрээр солино; GitHub-д түлхүүр оруулахгүй. Микрофон ашиглахгүй бол `CHIMEGE_TOKEN`-ыг орхиж болно.

## Анх удаа тохируулах

1. Supabase → SQL Editor дээр `supabase_trips.sql`, `supabase_admins.sql` файлуудыг ажиллуулна.
2. Админ нэмэх: `python3 create_admin.py`
