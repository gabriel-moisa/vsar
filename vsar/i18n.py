"""Small bilingual catalogue, shared by source and packaged launchers."""
import locale
import os


LANGUAGES = ("system", "en", "ro")


def language():
    try:
        from . import preferences
        chosen = preferences.read().get("language")
    except ImportError:
        chosen = None
    if chosen in ("ro", "en"):
        return chosen
    return "ro" if (os.getenv("LANGUAGE") or locale.getlocale()[0] or "").startswith("ro") else "en"


LANG = language()


def tr(text):
    if LANG == "ro" and text:
        return RO.get(text, text)
    return text


RO = {'Studio': 'Studio',
 'Capture': 'Captură',
 'Audio': 'Sunet',
 'Effects': 'Efecte',
 'Settings': 'Setări',
 'History': 'Istoric',
 'Video quality': 'Calitate video',
 'Custom · kbit/s': 'Personalizată · kbit/s',
 'Default': 'Implicit',
 'Economy': 'Economică',
 'Standard': 'Standard',
 'High': 'Înaltă',
 'Custom': 'Personalizată',
 'Economy 1 Mbps · Standard 4 Mbps · High 8 Mbps': 'Economică 1 Mbps · Standard 4 Mbps · Înaltă 8 Mbps',
 'Stop after (minutes)': 'Oprire după (minute)',
 '0 disables the limit. Paused time is excluded.': '0 dezactivează limita. Pauzele nu se contorizează.',
 'Minimize on start': 'Minimizare la pornire',
 'Replay buffer': 'Reluare instantanee',
 'Off': 'Oprită',
 'Replay replaces normal recording. Use WebM and Single file. Save recent complete segments with Ctrl+B. Stop saves the last buffer.': 'Reluarea '
                                                                                                                                       'înlocuiește '
                                                                                                                                       'înregistrarea '
                                                                                                                                       'obișnuită. '
                                                                                                                                       'Alege '
                                                                                                                                       'WebM '
                                                                                                                                       'și '
                                                                                                                                       'Fișier '
                                                                                                                                       'unic. '
                                                                                                                                       'Ctrl+B '
                                                                                                                                       'salvează '
                                                                                                                                       'ultimele '
                                                                                                                                       'segmente '
                                                                                                                                       'complete. '
                                                                                                                                       'La '
                                                                                                                                       'oprire '
                                                                                                                                       'se '
                                                                                                                                       'salvează '
                                                                                                                                       'ultima '
                                                                                                                                       'secvență.',
 'Schedule · local time': 'Programare · ora locală',
 'Schedule start': 'Programează pornirea',
 'Keep VSAR running. The desktop may ask you to select a screen at the scheduled time.': 'Lasă VSAR deschis. '
                                                                                         'La ora programată, '
                                                                                         'sistemul poate '
                                                                                         'cere să alegi '
                                                                                         'ecranul.',
 'Separate audio tracks': 'Piste audio separate',
 'With both inputs enabled, track 1 is system audio and track 2 is the microphone.': 'Cu ambele surse '
                                                                                     'active, prima pistă '
                                                                                     'conține sunetul '
                                                                                     'sistemului și a doua '
                                                                                     'microfonul.',
 'System audio (%)': 'Sunetul sistemului (%)',
 'Microphone (%)': 'Microfon (%)',
 'Mute system audio': 'Dezactivează sunetul sistemului',
 'Mute microphone': 'Dezactivează microfonul',
 'Unmute microphone': 'Reactivează microfonul',
 'Levels affect the recording only. You can change them while recording.': 'Poți regla nivelurile în timpul '
                                                                           'filmării. Volumul sistemului '
                                                                           'rămâne neschimbat.',
 'Live drawing panel': 'Panou de desen în direct',
 'Highlight pointer and clicks': 'Evidențiază cursorul și clicurile',
 'Move or click in the presentation preview to highlight a point in the video. Draw with a colored pen. Keep the preview outside the recorded area.': 'Mișcă '
                                                                                                                                                      'mouse-ul '
                                                                                                                                                      'sau '
                                                                                                                                                      'apasă '
                                                                                                                                                      'în '
                                                                                                                                                      'previzualizare '
                                                                                                                                                      'pentru '
                                                                                                                                                      'a '
                                                                                                                                                      'evidenția '
                                                                                                                                                      'un '
                                                                                                                                                      'punct. '
                                                                                                                                                      'Desenează '
                                                                                                                                                      'cu '
                                                                                                                                                      'un '
                                                                                                                                                      'creion '
                                                                                                                                                      'colorat. '
                                                                                                                                                      'Ține '
                                                                                                                                                      'panoul '
                                                                                                                                                      'în '
                                                                                                                                                      'afara '
                                                                                                                                                      'zonei '
                                                                                                                                                      'înregistrate.',
 'Select PNG logo': 'Alege sigla PNG',
 'Remove logo': 'Elimină sigla',
 'The logo appears in the upper right of the video.': 'Sigla apare în dreapta sus.',
 'Appearance': 'Aspect',
 'Language': 'Limbă',
 'System': 'Sistem',
 'Dark': 'Întunecat',
 'Light': 'Luminos',
 'English': 'Engleză',
 'Restart VSAR to change the language.': 'Repornește VSAR pentru schimbarea limbii.',
 'Enable global shortcuts': 'Activează scurtăturile globale',
 'Disable global shortcuts': 'Dezactivează scurtăturile globale',
 'Global shortcuts inactive': 'Scurtături globale inactive',
 'The desktop must support the GlobalShortcuts portal.': 'Mediul grafic trebuie să accepte portalul '
                                                         'GlobalShortcuts.',
 'Check for updates': 'Caută actualizări',
 'Only contacts GitHub when you request a check.': 'VSAR contactează GitHub doar la cererea ta.',
 'View releases': 'Vezi versiunile',
 'Refresh': 'Reîncarcă',
 'New release available': 'Versiune nouă disponibilă',
 'No newer release': 'Nu există o versiune mai nouă',
 'Checking…': 'Se verifică…',
 'Update check failed': 'Verificarea a eșuat',
 'Recovering a copy…': 'Se recuperează o copie…',
 'Recovered': 'Recuperat',
 'Recover copy': 'Recuperează o copie',
 'Open': 'Deschide',
 'Cancel': 'Anulează',
 'No logo': 'Fără siglă',
 'Start or stop recording': 'Pornește sau oprește înregistrarea',
 'Pause or resume': 'Pauză sau reluare',
 'Save replay': 'Salvează secvența',
 'Recordings in this folder': 'Înregistrări în acest dosar',
 'Enter a future date and time': 'Introdu o dată și o oră viitoare',
 'Red': 'Roșu',
 'Yellow': 'Galben',
 'Blue': 'Albastru',
 'Pointer': 'Cursor',
 'Undo': 'Anulează ultima linie',
 'Clear': 'Șterge desenul',
 'Presentation': 'Prezentare',
 'Draw here. Keep this panel outside the captured area.': 'Desenează aici. Ține panoul în afara capturii.',
 'Settings and history': 'Setări și istoric',
 'None': 'Nimic',
 'Screen': 'Ecran',
 'Window': 'Fereastră',
 'Area': 'Zonă',
 'Webcam': 'Cameră',
 'System audio': 'Sunet sistem',
 'Microphone': 'Microfon',
 'Countdown': 'Temporizator',
 'Auto split': 'Împărțire',
 'Single file': 'Fișier unic',
 'Save to': 'Salvează în',
 'Start recording': 'Începe înregistrarea',
 'Stop and save': 'Oprește și salvează',
 'Pause': 'Pauză',
 'Resume': 'Reia',
 'Screenshot': 'Captură',
 'Open screenshot': 'Deschide captura',
 'Open last recording': 'Deschide ultima înregistrare',
 'Open recording folder': 'Deschide dosarul înregistrării',
 'Open output folder': 'Deschide destinația',
 'Check available resources': 'Verifică resursele disponibile',
 'Compatibility · VSAR': 'Compatibilitate · VSAR',
 'Checking resources…': 'Se verifică resursele…',
 'Choose output folder': 'Alege destinația',
 'Choose': 'Alege',
 'Choose a local folder.': 'Alege un dosar local.',
 'Choose a source when you start recording.': 'Alege sursa la pornirea înregistrării.',
 'Choose a video source or None for audio only.': 'Alege sursa video sau Nimic pentru a înregistra doar '
                                                  'sunetul.',
 'Approximate length of each part. Recording continues between files.': 'Durata aproximativă a fiecărei '
                                                                        'părți. Înregistrarea continuă între '
                                                                        'fișiere.',
 'Record picture-in-picture': 'Înregistrează imagine în imagine',
 'Webcam overlay': 'Suprapunere cameră',
 'Audio only · No screen or webcam capture': 'Doar sunet · Fără ecran sau cameră',
 'Webcam only · No screen capture': 'Doar cameră · Fără ecran',
 'Webcam overlay on · Click the camera name to position it.': 'Cameră suprapusă · Apasă pe numele camerei '
                                                              'pentru poziționare.',
 'Video only · No audio capture': 'Doar video · Fără sunet',
 'All sources are off. Select video or audio to record.': 'Toate sursele sunt oprite. Alege o sursă video '
                                                          'sau audio.',
 'No recording format available. Check compatibility for details.': 'Niciun format disponibil. Verifică '
                                                                    'resursele.',
 'No camera detected. Open Webcam to refresh.': 'Nu am găsit camera. Deschide panoul camerei pentru '
                                                'reîncărcare.',
 'Camera unavailable. Open Webcam to refresh and choose a device.': 'Camera nu este disponibilă. Reîncarcă '
                                                                    'lista și alege o cameră.',
 'Pause or resume (Ctrl+P)': 'Pauză sau reluare (Ctrl+P)',
 'Take a screenshot (Ctrl+S)': 'Captură de ecran (Ctrl+S)',
 'Choose what to capture in the system dialog.': 'Alege ce vrei să capturezi în dialogul sistemului.',
 'Saving screenshot…': 'Se salvează captura…',
 'Choose a display.': 'Alege un monitor.',
 'Choose a window.': 'Alege o fereastră.',
 'Choose a display to select an area.': 'Alege un monitor pentru a selecta o zonă.',
 'Preparing preview…': 'Se pregătește previzualizarea…',
 'Drag to select an area.': 'Trage pentru a selecta zona.',
 'Area selected.': 'Zonă selectată.',
 'Starting recording…': 'Pornește înregistrarea…',
 'Recording': 'Înregistrare',
 'Saving recording…': 'Se salvează înregistrarea…',
 'Saving…': 'Se salvează…',
 'Paused · Sources remain connected': 'Pauză · Sursele rămân conectate',
 'Stopped automatically because disk space is low.': 'Oprire automată din lipsă de spațiu.',
 'The recording file is no longer accessible.': 'Fișierul nu mai este accesibil.',
 'The display did not send a frame.': 'Monitorul nu a trimis niciun cadru.',
 'Recording timed out. Check your sources.': 'Timpul de așteptare a expirat. Verifică sursele.',
 'Recording cancelled.': 'Înregistrare anulată.',
 'Unavailable': 'Indisponibil',
 'WebM Opus uses about 0.72 MB/min. MKA FLAC preserves the mixed audio losslessly.': 'WebM Opus folosește '
                                                                                     'circa 0,72 MB/min. MKA '
                                                                                     'FLAC păstrează sunetul '
                                                                                     'fără pierderi.',
 'Compact WebM VP9 uses about 13 MB/min at the target bitrate with audio. Choose MP4 with H.264 and AAC for compatibility.': 'WebM '
                                                                                                                             'VP9 '
                                                                                                                             'compact '
                                                                                                                             'folosește '
                                                                                                                             'circa '
                                                                                                                             '13 '
                                                                                                                             'MB/min '
                                                                                                                             'cu '
                                                                                                                             'sunet. '
                                                                                                                             'Alege '
                                                                                                                             'MP4 '
                                                                                                                             'cu '
                                                                                                                             'H.264 '
                                                                                                                             'și '
                                                                                                                             'AAC '
                                                                                                                             'pentru '
                                                                                                                             'compatibilitate.',
 'Select recording sources first.': 'Selectează mai întâi sursele.',
 'Scheduled': 'Programat',
 'Scheduled time missed': 'Ora programată a trecut',
 'Replay needs WebM and Single file.': 'Pentru reluare alege WebM și Fișier unic.',
 'Replay requires FFmpeg and ffprobe.': 'Reluarea necesită FFmpeg și ffprobe.',
 'Wait for the first replay segment.': 'Așteaptă primul segment.',
 'Replay saved': 'Secvență salvată',
 'Saving replay…': 'Se salvează secvența…',
 'Replay saved. Some temporary clips remain.': 'Secvență salvată. Au rămas unele fișiere temporare.',
 'Replay': 'Reluare',
 'Mic muted': 'Microfon dezactivat',
 'about {time} left': 'mai sunt circa {time}',
 'No camera': 'Fără cameră',
 'Refresh cameras': 'Reîncarcă lista camerelor',
 'Auto': 'Automat',
 'Fixed frame rate': 'Frecvență fixă',
 'Temporarily stop auto-exposure from reducing the frame rate. The image may be darker in low light.': 'Împiedică '
                                                                                                       'temporar '
                                                                                                       'expunerea '
                                                                                                       'automată '
                                                                                                       'să '
                                                                                                       'reducă '
                                                                                                       'frecvența. '
                                                                                                       'Imaginea '
                                                                                                       'poate '
                                                                                                       'fi '
                                                                                                       'mai '
                                                                                                       'întunecată.',
 'Camera input only. The overlay keeps the size of the selected desktop source.': 'Doar pentru cameră. '
                                                                                  'Suprapunerea păstrează '
                                                                                  'dimensiunile sursei '
                                                                                  'video.',
 'Live camera': 'Cameră în direct',
 'Drag the camera to move it in your recording.': 'Trage camera pentru a o muta în înregistrare.',
 'The camera starts after the countdown. No desktop video is recorded.': 'Camera pornește după numărătoarea '
                                                                         'inversă. Ecranul nu este '
                                                                         'înregistrat.',
 'Drag the tile to position it. Turn on the Webcam switch to include it in your recording.': 'Trage imaginea '
                                                                                             'pentru '
                                                                                             'poziționare. '
                                                                                             'Activează '
                                                                                             'camera pentru '
                                                                                             'a o include în '
                                                                                             'înregistrare.',
 'Camera input': 'Rezoluție cameră',
 'Size': 'Dimensiune',
 'Auto prefers 1280 × 720. Available sizes depend on the selected frame rate.': 'Modul automat preferă 1280 '
                                                                                '× 720. Dimensiunile depind '
                                                                                'de frecvență.',
 'No camera detected': 'Nicio cameră detectată',
 'Connect a camera and click Refresh.': 'Conectează o cameră și apasă Reîncarcă.',
 'No exact sizes detected. Auto will negotiate a compatible mode.': 'Nu s-au detectat dimensiuni exacte. '
                                                                    'Modul automat va alege una compatibilă.',
 '4K needs more CPU and disk space. Try H.264 and check the camera rate.': '4K necesită mai mult procesor și '
                                                                           'spațiu. Încearcă H.264 și '
                                                                           'verifică frecvența.',
 'Select an area': 'Selectează o zonă',
 'Drag to select an area': 'Trage pentru a selecta o zonă',
 'Use area': 'Folosește zona',
 'Select at least 16 × 16 px': 'Selectează cel puțin 16 × 16 px',
 'Select audio device': 'Alege dispozitivul audio',
 'Disable this audio source': 'Oprește sursa audio',
 'Audio source off': 'Sursă audio oprită',
 'Show VSAR': 'Afișează VSAR',
 'Take screenshot': 'Captură de ecran',
 'Quit VSAR': 'Ieși din VSAR',
 'Selecting': 'Selectare',
 'Idle': 'În așteptare',
 'Saving': 'Salvare',
 'Paused': 'Pauză',
 'Starting': 'Pornire',
 'Below −60 dBFS': 'Sub −60 dBFS',
 'No playable data': 'Nu există date redabile',
 'Low disk space. Choose a folder with at least 512 MiB free.': 'Spațiu insuficient. Alege un dosar cu '
                                                                'minimum 512 MiB liberi.',
 'Choose another device.': 'Alege un alt dispozitiv.',
 'Audio output': 'Ieșire audio',
 'Check your audio server and the pactl command.': 'Verifică serverul audio și comanda pactl.',
 'Audio device list unavailable.': 'Lista dispozitivelor audio nu este disponibilă.',
 'Available': 'Disponibil',
 'Display': 'Afișaj',
 'System tray': 'Bară de sistem',
 'Output folder': 'Destinație',
 'Video portal': 'Portal video',
 'Camera controls': 'Comenzi cameră',
 'Audio only': 'Doar sunet',
 'Session': 'Sesiune',
 'Available logical CPUs': 'Procesoare logice disponibile',
 'Available RAM': 'Memorie RAM disponibilă',
 'Libraries': 'Biblioteci',
 'Start VSAR in a local desktop session.': 'Pornește VSAR într-o sesiune grafică locală.',
 'Not advertised by the portal': 'Neanunțat de portal',
 'Screenshot portal unavailable.': 'Portalul de captură nu este disponibil.',
 'GStreamer plugin installed': 'Modul GStreamer instalat',
 'PipeWire server': 'Server PipeWire',
 'Screen capture connects through the desktop portal.': 'Captura ecranului se conectează prin portalul desktopului.',
 'Audio server': 'Server audio',
 'No audio encoder available': 'Niciun codor audio disponibil',
 'No usable recording format.': 'Niciun format de înregistrare utilizabil.',
 'Local connection available': 'Conexiune locală disponibilă',
 'Required dependencies': 'Dependențe necesare',
 'No V4L2 capture device detected': 'Nicio cameră V4L2 detectată',
 'Preview and crop': 'Previzualizare și decupare',
 'Requires a display source.': 'Necesită un ecran sursă.',
 'Optional hardware encoder unavailable.': 'Codor hardware opțional indisponibil.',
 'StatusNotifier host available': 'Gazdă StatusNotifier disponibilă',
 'Check the PipeWire service in your session.': 'Verifică serviciul PipeWire al sesiunii.',
 'Recording starts in {n} s': 'Înregistrarea începe în {n} s',
 'Part {n}': 'Partea {n}',
 'Camera {rate:.1f} fps': 'Cameră {rate:.1f} fps',
 '{n} missed': '{n} pierdute',
 '{n} parts saved in {name}': '{n} părți salvate în {name}',
 'Saved to {name}': 'Salvat în {name}',
 '{n} camera frames missed. Try a lower resolution.': '{n} cadre pierdute de cameră. Încearcă o rezoluție '
                                                      'mai mică.',
 '{title} is unavailable. Choose another device.': '{title} indisponibil. Alege alt dispozitiv.',
 'Webcam · VSAR': 'Cameră web · VSAR',
 'Show more': 'Arată mai multe'}

RO.update({
    "Unexpected download location": "Adresă de descărcare neașteptată",
    "No verified package for this system": "Nu există un pachet verificat pentru acest sistem",
    "Invalid version": "Versiune incorectă",
    "Package verification failed": "Verificarea pachetului a eșuat",
    "Installation cancelled or failed. Check your package manager.": "Instalare anulată sau eșuată. Verifică managerul de pachete.",
    "Install this update? [y/N] ": "Instalezi actualizarea? [d/N] ",
    "Update installed. Restart VSAR.": "Actualizare instalată. Repornește VSAR.",
    "Update failed": "Actualizarea a eșuat",
    "Check at startup once a day": "Verifică la pornire o dată pe zi",
    "Checks stable releases on GitHub. Installation needs your confirmation.": "Verifică versiunile stabile pe GitHub. Instalarea cere confirmare.",
    "Install update…": "Instalează actualizarea…",
    "Install VSAR {tag}?": "Instalezi VSAR {tag}?",
    "Download from GitHub, verify SHA-256 and open the system installer.": "Descarcă de pe GitHub, verifică suma SHA-256 și deschide programul de instalare al sistemului.",
    "Install": "Instalează",
    "Verifying and installing…": "Verificare și instalare…",
    "Finish installation in your software center.": "Finalizează instalarea în centrul de aplicații.",
})

RO.update({
    "GiB free": "GiB liberi",
    "{n} devices · default {name}": "{n} dispozitive · implicit {name}",
    "v4l2-ctl available": "v4l2-ctl disponibil",
    "The desktop portal denied capture.": "Portalul a refuzat captura.",
    "Recording stopped before the first frame.": "Înregistrarea s-a oprit înainte de primul cadru.",
    "Requires FFmpeg with libx264 and AAC.": "Necesită FFmpeg cu libx264 și AAC.",
})
