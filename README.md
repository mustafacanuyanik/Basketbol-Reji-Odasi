# Basketbol Reji Odası

Windows için Türkçe masaüstü uygulaması. Geniş açıyla çekilmiş basketbol videolarında oyuncu grubunu ve top adaylarını takip eder, kadraj hareketlerini yumuşatır ve maç bölümlerini birleştirir.

Python / Tkinter · OpenCV · Ultralytics YOLO11s · FFmpeg

## Windows 10 / 11 (x64)

**[Setup.exe indir](https://github.com/mustafacanuyanik/Basketbol-Reji-Odasi/releases/latest/download/Setup.exe)**

Kurucuyu çalıştırın ve Başlat menüsünden **Basketbol Reji Odası** uygulamasını açın. Python, FFmpeg, FFprobe ve takip modeli pakete dahildir. Kurulum ve yerel video düzenleme çevrimdışı çalışır. Kurucu dijital imza taşımıyor. Windows yayıncı uyarısı gösterebilir.

### Yeni sürüm oluşturma

Depo yöneticisi güncel ana dalda GitHub Releases üzerinden yeni bir `vX.Y.Z` etiketiyle sürüm yayımlayabilir veya aynı biçimde bir etiketi Git ile gönderebilir. [Windows Setup](https://github.com/mustafacanuyanik/Basketbol-Reji-Odasi/actions/workflows/setup.yml) uygulamanın ve kurucunun sürümünü etiketten alır. Kurucuyu oluşturur, geçici bir klasöre kurar, arayüzü, çevrimdışı yükleme testlerini, modeli ve video birleştirmeyi kontrol eder. Başarılı olursa ilgili sürüme imzasız `Setup.exe` dosyasını ekler. Mevcut kurucunun üzerine yazmaz. Etiket önceden gönderildiyse sürüm sayfasını da otomatik oluşturur.

Ana daldaki **Run workflow** yalnızca derleme ve test yapar. Başarısız bir sürüm işlemini Actions üzerinden yeniden çalıştırabilirsiniz. İş akışı yalnızca herkese açık asıl depoda, standart Windows çalıştırıcısında çalışır. Ücretli çalıştırıcı, önbellek veya Actions çıktı depolaması kullanmaz. Sürümler için iş akışını içeren bir commit seçin.

## Kaynak koddan kurulum (isteğe bağlı)

1. Windows 10/11 üzerinde 64 bit Python (Tkinter ve pip dahil), FFmpeg ve FFprobe kurun. Üç komut da PATH üzerinden erişilebilir olmalı.
2. Projeyi indirin. Proje dizininde PowerShell ile `./Kurulum.ps1` çalıştırın. Bu komut sanal ortam oluşturur, Python bağımlılıklarını kurar ve [YOLO11s ağırlıklarını](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt) indirip SHA-256 değerini doğrular.
3. **Baslat.cmd** dosyasını açın. Dosyalar sekmesinde yakınlaştırılacak kayıtları ve birleştirme sırasını seçin.
4. Ayarlar sekmesinden çözünürlük ve güç profilini belirleyin. İlerleme sekmesinden işi başlatın.

İlk kurulum internet gerektirir. Yerel düzenleme bundan sonra çevrimdışı çalışır. Maç dosyaları, model ağırlıkları, erişim bilgileri ve çalışma kayıtları Git deposuna dahil edilmez.

## Düzenleme

| Denetim | İşlev |
| --- | --- |
| Auto Zoom | 1,5×, 2× ya da 2,5× üst sınırı |
| Çıktı | FHD 1920×1080, QHD 2560×1440 veya UHD 3840×2160 |
| Core Power | CPU ve Intel Quick Sync için ayrı yük profilleri |
| Duraklat | Kare ve parça bazlı kayıt noktalarından sürdürme |
| Uyku Yok / Arka Plan Hızı | İşlem boyunca Windows güç yönetimi istekleri |

Otomatik kadraj sabit kare hızlı, yatay 16:9 kayıtlar içindir. Forma filtreleri bordo ve açık renkli takımlara göre ayarlandı. Farklı ışıklarda ve takım renklerinde sonuçlar değişebilir. Top görünmezken oyuncu grubuna öncelik verilir. Dijital zoom ve keskinleştirme kaynakta bulunmayan ayrıntıları geri getiremez.

## YouTube'a otomatik yükleme

**Her kullanıcı kendi Google Cloud projesini ve masaüstü OAuth JSON dosyasını kullanır.** Bu pakette ortak istemci, oturum veya API anahtarı yoktur. Düzenleme için Google hesabı gerekmez.

1. [Adım adım kurulum kılavuzunu](KULLANIM.txt) izleyerek YouTube Data API v3 hizmetini açın ve kendi masaüstü OAuth istemcinizi oluşturun.
2. YouTube sekmesinde **Google ile giriş yap** düğmesiyle JSON dosyanızı seçin. İlk deneme için **Gizli** görünürlüğünü ve **5 sn gizli test** düğmesini kullanın.
3. İki veya daha fazla videoyu sıralayın. Başlığı ve görünürlüğü seçin, otomatik yüklemeyi açın ve işi başlatırken onaylayın. Uygulama yeni birleşik videoyu doğruladıktan sonra doğrudan YouTube'a gönderir.

[YouTube yükleme kuralları](https://developers.google.com/youtube/v3/docs/videos/insert) uyarınca denetlenmemiş projelerin yüklemeleri gizli kalabilir. Sonucu [YouTube Studio](https://studio.youtube.com/) üzerinden kontrol edin.

### Gizlilik ve test

Uygulama yalnızca youtube.upload iznini ister. İstemci bilgileri ve oturum Windows DPAPI ile %LOCALAPPDATA%\Basketbol4K\community-v1 altında korunur. İndirilen JSON dosyanızı, çalışma klasörünüzü veya günlükleri paylaşmayın. Bağlantıyı kaldır seçeneği yerel istemciyi ve izni temizler. Google tarafındaki erişimi [hesap bağlantılarından](https://myaccount.google.com/connections) kaldırabilirsiniz.

Windows üzerinde sanal ortamda `python -B -m unittest test_upload` ile yükleme testlerini ve `python -B Basketbol.pyw --test` ile arayüz testini çalıştırabilirsiniz. Bu testler YouTube'a video göndermez.
