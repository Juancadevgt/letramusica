# 🎤 LetraMusica

Karaoke con estilo en la consola — pega un link de YouTube y la app descarga el audio, busca la letra sincronizada y la muestra al ritmo con colores, gradientes y efecto karaoke palabra por palabra.

Perfecta para grabar videos cortos de redes sociales mostrando tu amor por el código.

## ✨ Características

- **Pega un link de YouTube** y listo — descarga el audio automáticamente
- **Letra sincronizada automática** desde [lrclib.net](https://lrclib.net) (millones de canciones)
- **Efecto karaoke** palabra por palabra con gradientes animados
- **Arte ASCII** del título de la canción
- **Caché local** — las canciones que ya reprodujiste cargan al instante
- También funciona con MP3 locales y archivos `.lrc` manuales

## 📦 Instalación

### 1. Instala FFmpeg (requerido para descargar de YouTube)

En Windows con winget:
```powershell
winget install ffmpeg
```

O con chocolatey: `choco install ffmpeg`

### 2. Instala las dependencias de Python

```powershell
pip install -r requirements.txt
```

## 🚀 Uso

### Modo más fácil: link de YouTube

```powershell
python player.py "https://www.youtube.com/watch?v=kJQP7kiw5Fk"
```

La app:
1. Descarga el audio
2. Detecta artista y título
3. Busca la letra sincronizada
4. Arranca el karaoke

### Buscar por nombre

```powershell
python player.py --search "bad bunny monaco"
```

### MP3 local

```powershell
python player.py "C:\Musica\cancion.mp3"
```

### MP3 local + letra manual

```powershell
python player.py cancion.mp3 --lrc letra.lrc
```

### Forzar artista y título (si la detección falla)

```powershell
python player.py "https://youtube.com/..." --artist "Bad Bunny" --title "Monaco"
```

## 📝 Formato `.lrc`

Es el formato estándar de letras sincronizadas:

```
[ti:Titulo de la cancion]
[ar:Artista]
[00:12.50]Primera linea de la letra
[00:15.20]Segunda linea
[00:18.00]Tercera linea
```

Puedes descargar archivos `.lrc` de cualquier canción en [lrclib.net](https://lrclib.net) o crear los tuyos en cualquier editor de texto.

## 🎬 Tips para grabar para redes sociales

- Maximiza la ventana de PowerShell antes de grabar
- Usa una fuente monoespaciada bonita (Cascadia Code, JetBrains Mono)
- Configura el tema de la terminal con fondo oscuro para que los colores resalten
- Graba con OBS, ShareX o el grabador integrado de Windows (Win+G)
- Los primeros 3 segundos del intro con arte ASCII son perfectos como gancho

## ⚖️ Nota legal

- **YouTube**: la descarga de audio con `yt-dlp` es para uso personal/educativo. Si publicas el video resultante en redes, recuerda que la canción puede tener copyright y la plataforma podría aplicar Content ID.
- **Spotify**: no se puede descargar audio (DRM). Esta app no lo intenta.

## 🐛 Problemas comunes

**"Failed to extract any player response" (YouTube)**
Tu red está bloqueando o filtrando las respuestas de YouTube. Es típico en redes corporativas con firewall/proxy. Soluciones:
- Conéctate a otra red (datos móviles, casa)
- Usa una VPN
- O usa el modo offline: descarga el MP3 manualmente por otra vía y pásalo a la app:
  ```powershell
  py player.py "C:\Musica\mi_cancion.mp3"
  ```
  La app buscará la letra en lrclib.net usando el nombre del archivo, o puedes pasarla con `--lrc`.

**"CERTIFICATE_VERIFY_FAILED" (SSL)**
Python 3.14 en Windows a veces no encuentra los certificados raíz. La app ya inyecta `truststore` para usar el almacén nativo. Si aún falla:
```powershell
py -m pip install --upgrade truststore certifi
```

**"No se encontró letra sincronizada"**
La canción no está en lrclib.net. Soluciones:
- Pasa `--artist` y `--title` correctos por si la detección automática falló
- Descarga el `.lrc` manualmente desde lrclib.net y úsalo con `--lrc`

**"FFmpeg not found"**
Instala FFmpeg (ver sección de instalación) y reinicia tu terminal.

**El audio no suena**
Pygame puede tener problemas con MP3 corruptos. Borra `cache/audio/` y vuelve a descargar.

## 🎵 Modo offline (recomendado si la red bloquea YouTube)

1. Descarga el MP3 que quieras por otro medio (tu biblioteca personal, otra herramienta, etc.)
2. Ejecuta:
   ```powershell
   py player.py "ruta\a\cancion.mp3"
   ```
3. La app buscará la letra automáticamente en lrclib.net. Si no la encuentra, puedes:
   - Bajar el `.lrc` manualmente de [lrclib.net](https://lrclib.net) y pasarlo con `--lrc archivo.lrc`
   - Forzar el artista/título con `--artist "X" --title "Y"`

## 🎬 Demo incluida

El proyecto incluye un `demo.lrc` y puedes generar un `demo.mp3` de prueba con:
```powershell
ffmpeg -y -f lavfi -i "sine=frequency=440:duration=30:beep_factor=4" -b:a 192k demo.mp3
py player.py demo.mp3 --lrc demo.lrc
```
