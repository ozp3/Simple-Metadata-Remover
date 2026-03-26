# Video Metadata Remover

Video dosyalarındaki metadata'yı (kayıt tarihi, konum, cihaz bilgisi, encoder vb.) temizleyen masaüstü uygulaması.

![Python](https://img.shields.io/badge/Python-3.8+-blue) ![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey) ![License](https://img.shields.io/badge/License-MIT-green)

## Özellikler

- MP4, MKV, AVI, MOV, WEBM, FLV, WMV formatlarını destekler
- Silmeden önce mevcut metadata'yı önizleme
- Yeni dosyaya kaydetme veya orijinalin üzerine yazma
- Video yeniden kodlamaz — hızlı ve kayıpsız işlem
- FFmpeg dahil, ayrıca kurulum gerektirmez (exe sürümü)

## Desteklenen Formatlar

| Format | Uzantı |
|--------|--------|
| MPEG-4 | `.mp4` |
| Matroska | `.mkv` |
| AVI | `.avi` |
| QuickTime | `.mov` |
| WebM | `.webm` |
| Flash Video | `.flv` |
| Windows Media | `.wmv` |

## Kullanım

### Exe (Önerilen)

1. [Releases](../../releases) sayfasından `VideoMetadataRemover.exe` dosyasını indirin
2. Çift tıklayarak çalıştırın — kurulum gerekmez

### Python ile

**Gereksinimler:**
- Python 3.8+
- FFmpeg (`ffmpeg` ve `ffprobe` PATH'te olmalı)

```bash
git clone https://github.com/kullanici-adi/VideoMetadataRemover.git
cd VideoMetadataRemover
python main.py
```

#### FFmpeg Kurulumu

1. [ffmpeg.org](https://ffmpeg.org/download.html) adresinden indirin
2. `C:\ffmpeg` klasörüne çıkartın
3. `C:\ffmpeg` yolunu sistem PATH'ine ekleyin

## Exe Olarak Derleme

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "VideoMetadataRemover" \
  --add-data "C:/ffmpeg/ffmpeg.exe;." \
  --add-data "C:/ffmpeg/ffprobe.exe;." \
  main.py
```

Çıktı: `dist/VideoMetadataRemover.exe`

## Ekran Görüntüsü

Uygulama açıldığında dosyayı seçip mevcut metadata'yı görüntüleyebilir, ardından tek tıkla temizleyebilirsiniz.

## Lisans

MIT
