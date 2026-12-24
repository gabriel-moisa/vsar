# VSAR — Video Screen and Audio Recorder for Linux

[English](README.md) · [Pachete pentru descărcare](https://github.com/gabriel-moisa/vsar/releases)

Capturi de ecran și înregistrări video pentru Linux. Prima versiune vizează Ubuntu cu GNOME și Wayland. Fișierele rămân pe calculator.

![Fereastra principală a aplicației VSAR](docs/vsar.png)

## Instalare și pornire

**Pachet Ubuntu.** Pachetul este distribuit independent de arhiva oficială Ubuntu. Poți descărca arhiva de
instalare din [Releases](https://github.com/gabriel-moisa/vsar/releases), o poți extrage și apoi poți rula
`./install.sh` în folderul rezultat. Din proiectul cu pachetul construit, rulează `./install.sh`. Scriptul
cere autorizare prin sudo și lasă APT să rezolve dependențele. Dacă ai descărcat doar fișierul .deb, deschide
un terminal în folderul acestuia și rulează comanda de mai jos.

```sh
sudo apt install ./vsar_0.2.0-1_all.deb
```

Pornește **VSAR** din meniu sau prin comanda `vsar`. Pentru diagnostic folosește `vsar --check`. Dezinstalarea cu `sudo apt remove vsar` păstrează capturile personale. Pachetul local nu adaugă depozite, nu pornește servicii proprii și nu instalează actualizări automate.

**Rulare din surse.** Poți folosi în continuare `./run.sh` și `./run.sh --check`, fără să instalezi pachetul VSAR. Ambele variante utilizează Python și bibliotecile sistemului. Aplicația rulează cu drepturile utilizatorului.

**Construire.** În directorul sursă cu subfolderul `debian/`, rulează `./build-deb.sh`. Sunt necesare dpkg-dev, debhelper, dh-python, desktop-file-utils și dependențele de test din `debian/control`. Scriptul generează pachetul binar și fișierele sursă Debian în `dist/`. Pentru pașii de publicare vezi [Pregătirea arhivei](docs/ubuntu.md).

Licența aplicației este [MIT](LICENSE). Proiectul a fost realizat prin „vibe coding”, cu OpenAI Codex ca partener de programare.

## Compatibilitate Ubuntu

Apasă **Compatibility** în bara de sus sau rulează `./run.sh --check` din sesiunea desktop. Raportul afișează distribuția, arhitectura, versiunile bibliotecilor, procesoarele logice accesibile, memoria disponibilă, spațiul de stocare, portalul, serverele video și audio, dispozitivele implicite și formatele detectate. Verificarea nu începe o captură și nu instalează pachete.

- **✓** indică o resursă detectată. Raportul nu măsoară performanța la rezoluția monitorului.
- **!** indică o funcție opțională indisponibilă sau o verificare neconcludentă.
- **✗** indică o problemă care blochează înregistrarea video. Comanda întoarce codul 1 dacă există asemenea probleme, altfel 0.
- Interfața verifică folderul ales. Comanda din terminal verifică destinația implicită. Permisiunile sunt estimate pe cel mai apropiat director existent și verificate efectiv la salvare.
- La pornire, lista de surse reflectă tipurile anunțate de portal. Lista de formate depinde de modulele locale. După instalarea unor componente noi, repornește VSAR. Meniurile dispozitivelor audio se actualizează la deschidere.

### Configurații verificate pe x86-64

[Rezultatele testelor cu Logitech BRIO](docs/testing.md) sunt disponibile în engleză.

| Pachete Ubuntu | Python | GTK | GStreamer | Test de integrare |
| --- | --- | --- | --- | --- |
| 22.04 LTS | 3.10 | 4.6 | 1.20 | Trecut, 4 profiluri |
| 24.04 LTS | 3.12 | 4.14 | 1.24 | Trecut, 5 profiluri |
| 26.04 LTS | 3.14 | 4.22 | 1.28 | Trecut, 5 profiluri |

Testele pentru VSAR 0.2.0 au rulat pe o gazdă Ubuntu 26.04, cu Python, bibliotecile și FFmpeg din 22.04 și 24.04 în medii izolate. Am folosit Xvfb, un portal și o bară de sistem simulate și servicii PipeWire private ale gazdei. Am verificat inclusiv împărțirea automată, capturile PNG, suprapunerea camerei și înregistrarea doar audio. Mai trebuie verificate dialogurile reale de partajare, mixarea cu dispozitive fizice și driverele fiecărei distribuții.

Pe 22.04, VSAR folosește selectorul de foldere disponibil în GTK 4.6. [Gtk.FileDialog](https://docs.gtk.org/gtk4/class.FileDialog.html) este disponibil din GTK 4.10. Versiunea testată de `mp4mux` din 22.04 nu acceptă VP9 în MP4. Profilul MP4 cu H.264 și AAC funcționează pe toate cele trei configurații testate.

## Alegerea surselor

- **Doar video** — selectează sursa video și alege **None** atât la **System audio**, cât și la **Microphone**.
- **Doar audio** — alege **None** la **Video**. Selectează doar microfonul, doar sunetul sistemului sau ambele. VSAR nu deschide camera și nu solicită partajarea ecranului. Alege **WebM · Opus** pentru fișiere compacte, aproximativ 0,72 MB/minut la 96 kbit/s, sau **MKA · FLAC** pentru comprimarea fără pierderi a mixului stereo. Ambele acceptă împărțirea automată.
- **Doar capturi PNG** — alege **None** la toate cele trei surse. Pornirea înregistrării este blocată atât în fereastră, cât și în meniul din bara de sistem. Butonul **Screenshot** rămâne disponibil.

Comutatoarele audio reflectă opțiunea selectată. Reactivarea unui comutator reia selecția anterioară.

## Înregistrare video

1. În rândul **Video** alege **Screen**, **Window** sau **Area** și 15, 30 sau 60 fps. Alege formatul, sunetul și destinația.
2. Apasă **Start recording**. În dialogul sistemului alege monitorul sau fereastra dorită. Poți alege o sursă video per înregistrare.
3. Pentru **Area**, selectează monitorul și trasează un dreptunghi pe previzualizare. Dimensiunile sunt exprimate în pixelii sursei. Poți redesena selecția. Confirmă cu **Use area** sau Enter. Esc anulează. VSAR primește acces la întregul monitor ales, folosește un cadru în memorie pentru selecție și scrie în video numai zona confirmată.
4. Numărătoarea inversă începe după selecție. Dacă înregistrezi tot ecranul, poți minimiza VSAR și reveni cu Alt+Tab.
5. Apasă **Stop and save**. Poți deschide ultima înregistrare din aplicație. Butonul cu folder din bara de sus deschide destinația curentă.

## Webcam și imagine în imagine

- Pentru a înregistra doar camera, alege **Webcam** pe rândul **Video**. În acest mod VSAR nu solicită acces la ecran.
- Pentru un vlog, alege **Screen**, **Window** sau **Area**, apoi pornește comutatorul **Webcam**. Apasă pe numele camerei pentru a alege dispozitivul. În fereastra de configurare, trage dreptunghiul albastru și reglează **Size**. Implicit, imaginea apare în dreapta jos și ocupă 25% din lățimea înregistrării.
- Poți muta și redimensiona imaginea în timpul filmării. Apasă din nou pe numele camerei pentru previzualizarea live. Închide fereastra de configurare pentru a continua filmarea. Dacă înregistrezi tot ecranul, comenzile pot apărea în video. Poți folosi un al doilea monitor sau modul **Window**.
- **Camera input** — Apasă pe numele camerei înainte de filmare. Cu `v4l-utils` instalat, VSAR interoghează dispozitivul și afișează rezoluțiile disponibile la 15, 30 sau 60 fps. Schimbarea frecvenței poate readuce selecția la **Auto**. Modul automat preferă 1280 × 720 și negociază până la 1080p. Manual poți selecta și 4K, dacă dispozitivul permite. Pentru 4K încearcă MP4 H.264.
- **Fixed frame rate** — Opțiunea este oprită implicit. Pe camerele compatibile, împiedică temporar expunerea automată să reducă frecvența. Imaginea poate fi mai întunecată. La oprire, VSAR încearcă să restabilească setarea anterioară.
- În timpul filmării, VSAR afișează frecvența măsurată la intrarea camerei și semnalează golurile în numerotarea cadrelor raportate de driver. Dacă apar pierderi, încearcă o rezoluție mai mică sau lumină suplimentară.
- La pornire, VSAR citește metadatele Linux. Panoul de configurare poate interoga dispozitivul fără să pornească filmarea. Așteaptă prima imagine înainte de a vorbi.
- Dacă imaginea lipsește, verifică obturatorul, permisiunile și dacă altă aplicație folosește camera. Încearcă altă intrare video.

## Pictograma din bara de sistem

Pe desktopurile cu suport AppIndicator sau StatusNotifier, cercul gol indică repausul. Linia galbenă apare la pregătire și salvare. Discul roșu și textul **REC** din meniu indică o înregistrare activă. Închiderea ferestrei cu **×** lasă aplicația în bară, inclusiv în timpul înregistrării. Folosește **Show VSAR** pentru a reveni, **Stop and save** pentru a salva sau **Quit VSAR** pentru a salva și ieși. În fereastră poți folosi **Ctrl+Q**.

Dacă bara dispare, VSAR redeschide fereastra ascunsă. Fără suport pentru pictogramă, închiderea ferestrei salvează înregistrarea și închide aplicația.

## Înregistrări lungi

În **Auto split** alege **5, 15, 30 sau 60 de minute**. Setarea implicită **Single file** păstrează comportamentul anterior. Pentru fiecare sesiune împărțită, VSAR creează un folder privat cu părți numerotate în ordinea redării. Butonul de la final deschide acel folder.

VSAR menține aceeași sesiune de captură și același encoder. Părțile încep cu un cadru-cheie, astfel că durata este aproximativă. Fiecare parte finalizată devine disponibilă în timpul înregistrării. Dacă se întrerupe alimentarea sau se umple discul, partea în curs poate rămâne incompletă. Fișierele deja încheiate nu se șterg automat. Împărțirea nu reduce spațiul total necesar.

Pentru continuitate audio, recomandăm WebM economic. În [testele cu MP4](docs/testing.md#debian-unstable-follow-up), FFmpeg 9.1 a scurtat sunetul la redarea unor segmente.
MP4 poate include eșantioane de umplere din cauza codecului sau a containerului. Un player care închide și redeschide fișiere poate introduce o pauză audibilă. Nu există o garanție de captură fără pierderi la suprasarcină sau la întreruperea surselor.

## Captură de ecran

Apasă **Screenshot** sau **Ctrl+S** când fereastra VSAR este activă. Alege ce vrei să surprinzi în dialogul sistemului. Opțiunile depind de [portalul Screenshot](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html). Selectarea imaginii este independentă de sursa video.

Poți face o captură și în timpul filmării. Înregistrarea continuă, iar dialogul de selecție poate apărea în video. VSAR salvează o copie PNG în folderul ales și păstrează originalul furnizat de sistem. Apasă **Open screenshot** pentru a verifica imaginea.

## Sunet

- Comutatoarele activează independent sunetul sistemului și microfonul. Microfonul este oprit inițial.
- Apasă **Default** pe rândul dorit pentru a vedea dispozitivele disponibile. Lista se actualizează la deschidere. Selecția manuală activează sursa respectivă. Alege din nou **Default** pentru a folosi dispozitivul implicit la pornirea înregistrării.
- VSAR verifică dacă dispozitivele selectate sunt disponibile înainte să înceapă înregistrarea. Alegerea unei ieșiri audio captează sunetul care este redat pe ea, inclusiv notificările. Dacă vrei să auzi o aplicație pe altă ieșire, schimbă rutarea în setările sistemului.
- Cu ambele surse active, sunetul se combină într-o singură pistă stereo, AAC sau Opus în funcție de profil. Folosește căști dacă microfonul preia sunetul difuzoarelor.

## Format și spațiu

| Profil | Video | Audio activ | Utilizare |
| --- | --- | --- | --- |
| WebM economic, implicit | VP9, țintă 1,6 Mbit/s | Opus 96 kbit/s | Fișiere compacte |
| WebM VP8 | VP8, rată adaptată la rezoluție și fps | Opus 128 kbit/s | Alternativă când VP9 solicită prea mult procesorul |
| MP4 H.264 + AAC | H.264, 8 biți, YUV 4:2:0 | AAC 128 kbit/s | Pentru distribuire. Necesită FFmpeg cu libx264 și AAC |
| MP4 VP9 | VP9, țintă 3,2 Mbit/s | Opus 128 kbit/s | Necesită player cu suport VP9 și Opus în MP4 |
| MKV VP8 | VP8, rată adaptată la rezoluție și fps | Opus 128 kbit/s | Container Matroska |

Profilul H.264 transferă fluxul către FFmpeg prin memorie. Fluxul brut nu se salvează pe disc. Pentru dimensiuni impare, adaugă un pixel negru la dreapta sau jos, după caz.

La rata țintă, profilul economic cu sunet folosește aproximativ 13 MB/minut. Dimensiunea reală variază cu imaginea și mișcarea. Aplicația afișează dimensiunea curentă în timpul înregistrării. Dacă sistemul nu ține pasul, încearcă 15 fps sau o zonă mai mică.

Implicit fișierele ajung în subfolderul `VSAR` din directorul video al utilizatorului, de obicei `~/Videos/VSAR`. Alegerea altui folder se aplică sesiunii curente. Aplicația verifică spațiul înainte de a porni și la fiecare jumătate de secundă în timpul înregistrării. Sub 512 MiB încearcă să oprească și să finalizeze fișierul. O întrerupere bruscă poate lăsa un fișier incomplet cu extensia `.part`.

## Dependențe

VSAR necesită GTK 4.6 sau mai recent. Pentru video sunt necesare PipeWire și [portalul ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) funcțional în sesiunea desktop. Sunetul poate proveni din PulseAudio sau din serviciul de compatibilitate PipeWire. Păstrează serviciul audio furnizat de distribuție.

Pe Ubuntu cu GNOME, verifică mai întâi `./run.sh --check`. Lista următoare include și componente opționale. Pentru alte desktopuri, folosește implementarea portalului potrivită desktopului.

```sh
sudo apt install python3-gi python3-gi-cairo gir1.2-dbusmenu-glib-0.4 gir1.2-gtk-4.0 gir1.2-gdkpixbuf-2.0 \
  gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
  gstreamer1.0-pipewire pipewire pipewire-bin pulseaudio-utils v4l-utils ffmpeg \
  xdg-desktop-portal xdg-desktop-portal-gnome
```

## Verificare

`/usr/bin/python3 -m unittest tests.test_segments` verifică împărțirea cu imagine de test și sunet silențios.
Include o secvență accelerată de 605 secunde cu părți de 300 de secunde, pentru WebM VP9 și MP4 H.264 când
acestea sunt disponibile. Testul verifică ordinea tuturor celor 9.075 de cadre numerotate, cadrele-cheie,
numărul de pachete audio, eșantioanele decodate și sincronizarea la fiecare tăietură. Există și o probă la 60
fps cu oprire exact pe limita dintre segmente. Testul necesită FFmpeg.

Din directorul proiectului, rulează `/usr/bin/python3 -m unittest tests.test_compat` pentru verificările de compatibilitate și `./tests/integration.sh` pentru integrare. Testul de integrare folosește pe gazdă și `pipewire-pulse`, `wireplumber` cu profilul policy, `gstreamer1.0-tools`, `dbus-daemon`, `xvfb` și `xauth`.

Testul pornește un afișaj virtual și instanțe private D-Bus, PipeWire și WirePlumber. Simulează portalul,
furnizează o imagine în mișcare și dispozitive audio virtuale silențioase. Controlează interfața GTK și
verifică fișierele cu ffprobe și FFmpeg. Verifică pictograma din bară, ascunderea ferestrei, salvarea la
ieșire și poziția camerei virtuale în fișierul rezultat. Acoperă captura PNG, anularea, alegerea surselor,
decuparea, numărătoarea inversă, cele trei frecvențe video, profilurile disponibile, mixarea, captura fără
audio, oprirea din portal și limita de spațiu.

În mediul de test, FFmpeg 8.0.1 a raportat uneori `Error parsing Opus packet header` la sfârșitul fișierelor WebM și MKV. La verificarea detaliată, FFmpeg a decodat toate pachetele audio ale fișierului MKV analizat și a raportat zero erori de decodare. GStreamer a redat fluxul în modul de test fără erori.

Pentru verificarea manuală pe GNOME, înregistrează câteva secunde dintr-o fereastră de test, apoi redă fișierul. Verifică separat microfonul, sunetul sistemului și sincronizarea. Testul automat nu accesează microfonul fizic sau ecranul real.
