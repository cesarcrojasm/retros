# Retros

Aplicación personal para registrar las lecturas diarias de horómetro por máquina. La API FastAPI y la interfaz React se despliegan juntas en un proyecto Vercel; PostgreSQL y las fotos privadas viven en un proyecto Supabase independiente.

Las horas reales y facturables se guardan como enteros y se muestran sin sufijos de unidad; las horas facturables siempre igualan las reales.

## Desarrollo local

Requisitos: Node.js 20+, Python 3.12, GNU Make y acceso a una base PostgreSQL de Supabase. Desde PowerShell en la raíz del proyecto:

```powershell
Copy-Item backend\.env.example backend\.env
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\dev-requirements.txt
Set-Location frontend
npm install
Set-Location ..
```

Completa `DATABASE_URL`, `APP_PASSWORD`, `SESSION_SECRET`, `SUPABASE_URL` y `SUPABASE_SERVICE_ROLE_KEY` en `backend/.env`. Reemplaza los valores de ejemplo; no dejes textos `replace-with` ni URLs placeholder. La clave de Gemini es opcional para arrancar: sin ella la extracción informa que no está disponible y el usuario puede escribir la lectura. No uses `DISABLE_AUTH=true` fuera de desarrollo local.

En dos terminales:

```powershell
Set-Location backend
make dev
```

```powershell
Set-Location frontend
npm run dev
```

Vite envía `/api` al backend local y sirve la interfaz en `http://localhost:5175`. Para iniciar sesión necesitas `APP_PASSWORD` y `SESSION_SECRET`; el backend no necesita credenciales de Gemini para permitir el registro manual.

## Base de datos y almacenamiento

1. Usa el proyecto Supabase existente de Finance Tracker; no crees otro proyecto.
2. En **SQL Editor**, ejecuta `backend/migrations/*.sql` en orden. Si ya habías ejecutado `001_initial_schema.sql`, ejecuta ahora `002_integer_hour_readings.sql`; adapta las columnas de horas reales/facturables al nuevo requisito de enteros. La revisión actual encontró cero lecturas fraccionarias, así que esa migración no cambia los valores existentes.
3. En **Storage**, crea en ese proyecto el bucket `horometer-photos` como **privado**. Los endpoints de upload, extracción y visualización fallan explícitamente si el bucket/credenciales no están configurados.
4. En `backend/.env`, reutiliza el `DATABASE_URL` del proyecto Supabase compartido y configura `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` y `SUPABASE_STORAGE_BUCKET=horometer-photos`. `SUPABASE_URL` debe ser la URL base del proyecto (`https://<project-ref>.supabase.co`), sin añadir `/rest/v1` ni `/storage/v1`; el backend añade esas rutas. Conserva `APP_PASSWORD` y `SESSION_SECRET` propios de Retros; no copies los secretos de login de Finance Tracker. Mantén claves solo en `.env` local o variables privadas del proveedor; nunca en `VITE_*`.
5. Para conexiones desde funciones serverless, usa el connection string recomendado por Supabase para el entorno/runtime elegido (pooler cuando aplique), con SSL habilitado.

La aplicación guarda solo el path del objeto en Postgres; las fotos permanecen privadas y cada URL de lectura se firma por una hora. El navegador sube bytes directamente a Storage, no a una función Vercel. La separación de esquema es organizativa, no una frontera de permisos: las credenciales elevadas compartidas pueden acceder a ambas aplicaciones.

Si el navegador reporta un error CORS al subir a Storage, revisa la configuración de acceso del proyecto/bucket para permitir el dominio de la app. No conviertas el bucket en público como solución.

## Gemini (opcional hasta configurar la lectura automática)

1. Crea una API key en [Google AI Studio](https://aistudio.google.com/) y habilita facturación/límites según tu preferencia.
2. Guarda la clave como `GEMINI_API_KEY` **solo** en `.env` local y, después, en la configuración privada de Vercel. Nunca uses un prefijo `VITE_`.
3. `GEMINI_MODEL` permite cambiar el modelo; el valor por defecto es `gemini-flash-lite-latest`. Se evaluó frente a las 13 fotos de muestra en `images/` y leyó correctamente el horómetro en las 13 (13/13); `gemini-flash-latest` no se pudo evaluar de forma concluyente por errores intermitentes de disponibilidad (503) y tiempos de espera del proveedor durante la prueba, no por fallos de lectura confirmados. La extracción devuelve una sugerencia editable, nunca guarda datos por sí sola. Si no hay clave, el servicio falla o la foto no se lee, se puede introducir la lectura manualmente.

## Despliegue Vercel

1. Sube este proyecto a un repositorio privado propio. No incluyas `.env`, claves ni el directorio `.venv`.
2. En Vercel, importa el repositorio y deja **Root Directory** en la raíz (`.`). El proyecto usa `vercel_entry.py` como entrada FastAPI; `pyproject.toml` declara el runtime y sus dependencias, y `requirements.txt` las conserva para instalaciones locales. `vercel.json` genera el frontend y lo incluye en el bundle de la función.
3. Agrega en **Settings → Environment Variables**: `DATABASE_URL`, `APP_PASSWORD`, `SESSION_SECRET`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET` y, cuando la obtengas, `GEMINI_API_KEY`. `GEMINI_MODEL` es opcional. No configures `DISABLE_AUTH=true` ni pongas secretos en variables `VITE_*`.
4. Despliega y prueba el login, crear máquina, subir una de las fotos de `images/`, confirmar/editar horas, guardar y abrir el historial. No hace falta definir `VITE_API_URL`: frontend y API comparten origen y usan `/api`.

La documentación consultada el 7 de diciembre de 2026 indica que Hobby incluye 1 millón de invocaciones de Functions al mes y 4 horas de CPU activa; el máximo de duración por función es 300 s y el bundle Python admite hasta 500 MB. Las fotos van directo a Supabase para no depender del límite de cuerpos de una función. Revisa [precios de Vercel](https://vercel.com/pricing), [límites de Vercel](https://vercel.com/docs/limits) y [límites de Functions](https://vercel.com/docs/functions/limitations) antes de desplegar, pues pueden cambiar.

El runtime Python de Vercel admite FastAPI/ASGI, entrypoints configurados en `tool.vercel.entrypoint`, dependencias en `requirements.txt` y bundling de archivos incluidos. El despliegue de producción debe comprobarse después de crear la cuenta/proyecto Vercel, porque este proyecto no tiene todavía credenciales ni acceso a esos proveedores.

## Pruebas

Desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

```powershell
Set-Location frontend
npm test
```

Las pruebas del backend usan un cursor simulado y no requieren conectarse a PostgreSQL. Las 13 fotos originales de `images/` se conservan localmente para pruebas manuales y están excluidas del repositorio público. La prueba de carga del frontend usa un archivo sintético; las imágenes no se cargan automáticamente a Storage.

Para las instrucciones del paquete API, consulta [`backend/README.md`](./backend/README.md).
