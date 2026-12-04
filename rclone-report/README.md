<p align="center">
  <img src="assets/icon/rclone-report-512.png" alt="Rclone report" width="160">
</p>

<h1 align="center">Rclone report</h1>

<p align="center"><a href="#uz">Özbekça</a> · <a href="#en">English</a></p>

<!-- uz:start -->
<a name="uz"></a>

<p align="center">Rclone bulutga qanday ulanganini bitta buyruq bilan çizib körsatadigan Linux dasturi. Faqat öqiydi, heç narsani özgartirmaydi.</p>

<p align="center">
  <img src="https://img.shields.io/badge/platforma-faqat%20Linux-0e1528?logo=linux&logoColor=white" alt="Faqat Linux">
  <img src="https://img.shields.io/badge/litsenziya-MIT-378add" alt="MIT">
  <img src="https://img.shields.io/badge/rejim-faqat%20%C3%B6qiydi-97c459" alt="Faqat öqiydi">
  <img src="https://img.shields.io/badge/Claude%20Code%20bilan%20yaratilgan-Muallif%20tek%C5%9Firgan-d97757" alt="Claude Code bilan yaratilgan · Muallif tekşirgan">
</p>

<p align="center">
  <a href="https://github.com/nazmiddin255/rclone-report/releases/latest/download/rclone-report_1.0.0_all.deb"><img src="https://img.shields.io/badge/Yuklab%20oli%C5%9F-.deb-378add?style=for-the-badge&logo=debian&logoColor=white" alt="Yuklab oliş .deb"></a>
  <a href="https://github.com/nazmiddin255/rclone-report/releases/latest/download/rclone-report-1.0.0.tar.gz"><img src="https://img.shields.io/badge/Yuklab%20oli%C5%9F-.tar.gz-2a3a63?style=for-the-badge" alt="Yuklab oliş .tar.gz"></a>
  <a href="https://github.com/nazmiddin255/rclone-report/releases"><img src="https://img.shields.io/badge/Bar%C3%A7a-versiyalar-131d38?style=for-the-badge" alt="Barça versiyalar"></a>
</p>

```bash
sudo apt install ./rclone-report_1.0.0_all.deb
```

## Bu nima?

`rclone-report` kompyuteringizda rclone bulutga qanday ulanganini bir qaraşda körsatadi:

- qaysi bulut papkasi qaysi kompyuter papkasi bilan sinxronlanadi (`bisync`, `sync`, `copy`, `move`, `mount`);
- systemd timer bormi, yoqilganmi, keyingi işga tuşiş qaçon;
- oxirgi sinxronlaş muvaffaqiyatli bölganmi;
- Google Drive uçun şaxsiy Client ID işlatilyaptimi.

Natija terminalda çizma sifatida yoki kiçik oynada çiqadi. Dastur faqat öqiydi va heç narsani özgartirmaydi.

## Nima uçun yaratildi?

rclone kuçli dastur, lekin uning sozlamasi bir nedta joyga tarqalgan: `rclone.conf`, systemd service va timer fayllari, cron, bisync keşi. Hammasi töğri işlayotganini biliş uçun bir nedta buyruqni qölda tekşiriş kerak böladi. Bu dastur şu ma'lumotlarni bir joyga yiğib, tuşunarli çizma qilib beradi.

## Kimlarga kerak?

- bulutni rclone bilan ulagan va umumiy manzarani körmoqçi bölgan Linux foydalanuvçilariga;
- sozlamasi töğri işlayotganiga işonçi komil bölmagan yangi boşlovçilarga;
- boşqalarga rclone muammosini topişda yordam beradiganlarga.

## Nima kerak?

- Linux (Debian, Ubuntu va şunga öxşaş tizimlar);
- rclone;
- oyna uçun (ixtiyoriy): `python3-gi` va `gir1.2-gtk-3.0`.

macOS va Windows uçun emas: u yerda Google'ning rasmiy Google Drive dasturi bor, rclone kerak emas.

## Nimani qilmaydi

- Fayllarni sinxronlamaydi, köçirmaydi va öçirmaydi.
- rclone sozlamasini, hisoblarni va systemd'ni özgartirmaydi.
- Token, client secret va parollarni körsatmaydi va saqlamaydi (`rclone config show` işlatilmaydi).
- `--online` berilmasa, internetga çiqmaydi.
- Fonda işlamaydi: xizmat, timer yoki tray belgisi qöşmaydi.

## Nega şaxsiy Client ID kerak?

Google hammaga bitta umumiy kalit bera olmaydi, şuning uçun rclone har bir foydalanuvçidan özining Client ID va Secret kalitini yaratişni söraydi. Umumiy rclone kaliti sekin işlaşi va çeklangan bölişi mumkin. `rclone-report` buni aniqlaydi va ogohlantiradi.

OAuth consent screen "Testing" holatida qolsa, token 7 kundan keyin eskiradi (`invalid_grant`). Uni "In production" holatiga ötkazing, eskirgan tokenni esa `rclone config reconnect REMOTE:` bilan yangilang. Batafsil: [rclone Google Drive hujjati](https://rclone.org/drive/#making-your-own-client-id).

## Örnatiş

**.deb paket** (Debian, Ubuntu):

```bash
sudo apt install ./rclone-report_1.0.0_all.deb
```

Öçiriş:

```bash
sudo apt remove rclone-report
```

**.tar.gz** (örnatmasdan, papkadan işlatiş):

```bash
tar xzf rclone-report-1.0.0.tar.gz
./rclone-report-1.0.0/rclone-report
```

## Işlatiş

```bash
rclone-report              # terminalda hisobot
rclone-report --gui        # şu hisobot oynada
rclone-report --lang uz    # özbekça (yoki --lang en)
rclone-report --json       # JSON (sirlarsiz)
rclone-report --ascii      # faqat ASCII belgilar
rclone-report --online     # bulut papkalari borligini ham tekşiradi (faqat öqiydi)
```

| Holat | Ma'nosi | Çiqiş kodi |
|---|---|---|
| `OK` | Hammasi joyida | 0 |
| `WARN` | E'tibor beriş kerak (masalan, timer yöq yoki şaxsiy Client ID yöq) | 0 |
| `PROBLEM` | Muammo bor (masalan, oxirgi sinxronlaş muvaffaqiyatsiz) | 1 |
| `NOT CONNECTED` | Hali bulut ulanmagan yoki rclone örnatilmagan | 2 |

## Rasmlar

Terminal (`rclone-report --lang uz`):

```
 RCLONE REPORT                                            rclone 1.68.2 · Linux
 Holat: OK  (Hammasi joyida)

 BULUTDA                                  KOMPYUTERDA
 gdrive (Google Drive, şaxsiy Client ID)
  ├ Linux_Kompyuter/Documents          ⇄  ~/Documents                  ✔
  ├ Linux_Kompyuter/Pictures           ⇄  ~/Pictures                   ✔
  ├ Linux_Kompyuter/Videos             ⇄  ~/Videos                     ✔
  ├ Linux_Kompyuter/Kerakli_hujjatlar  ⇄  ~/Kerakli_hujjatlar          ✔
  └ Linux_Kompyuter/Kerakli_buyruqlar  ⇄  ~/Desktop/Kerakli_buyruqlar  ✔

 Usul              : bisync (ikki tomonlama)
 Timer             : yoqilgan, keyingisi 16:43, har 15 daqiqa
 Oxirgi sinxronlaş : muvaffaqiyatli
 Şaxsiy Client ID  : ha
```

<img src="assets/screenshots/terminal-uz.png" alt="Terminal" width="640">

Oyna (`rclone-report --gui`). Hammasi joyida, qisman sozlangan va ulanmagan holatlar:

<p>
  <img src="assets/screenshots/gui-connected-uz.png" alt="Hammasi joyida" width="32%">
  <img src="assets/screenshots/gui-partial-uz.png" alt="Qisman sozlangan" width="32%">
  <img src="assets/screenshots/gui-not-connected-uz.png" alt="Ulanmagan" width="32%">
</p>

Rasmlar soxta (test) ma'lumot bilan olingan.

## Köp beriladigan savollar

**Dastur fayllarimni özgartirmaydimi?**
Yöq. U faqat öqiydi. Testlar buni tekşiradi: dastur işlaşidan oldin va keyin soxta uy papkasidagi har bir faylning mazmuni va vaqti bir xil qolişi kerak.

**Tokenim yoki parolim körinib qolmaydimi?**
Yöq. `rclone.conf` dan faqat bulut nomi, turi va "bor/yöq" belgilari olinadi. Testlar soxta sirlar hisobotda, JSON'da va oynada çiqmasligini tekşiradi.

**"Timer yöq" deyapti. Bu xatomi?**
Yöq. Bu sinxronlaş faqat qölda bajarilişini bildiradi. Avtomatik sinxron kerak bölsa, systemd timer qöşing.

**rclone.conf şifrlangan bölsa-çi?**
Dastur bulutlar röyxatini öqiy olmaydi, lekin sinxron vazifalarini baribir körsatadi.

**Oyna oçilmayapti.**
`sudo apt install python3-gi gir1.2-gtk-3.0` buyruği bilan örnating. Grafik ekran bölmasa (masalan, serverda), dastur terminal hisobotini körsatadi.

## Xavfsizlik

- Barça taşqi buyruqlar bitta faylda (`runner.py`) va faqat ruxsat etilgan röyxat böyiça işga tuşiriladi: `rclone version`, `rclone config file`, `rclone listremotes --long`, `systemctl --user show|cat|list-timers|list-unit-files`, `systemctl show`, `crontab -l`, `journalctl --user -u UNIT -n 20 --no-pager`. Boşqa har qanday buyruq xato beradi.
- Shell işlatilmaydi, har bir buyruqqa 5 soniya vaqt beriladi.
- `rclone.conf` özimizning kiçik parserimiz bilan öqiladi; `rclone config show` va `rclone config dump` işlatilmaydi.
- `--online` faqat `rclone lsd REMOTE:PATH --max-depth 0` ni işlatadi va avval nimani bajarişini yozib körsatadi.
- Paket örnatilganda yoki öçirilganda heç qanday skript işlamaydi va uy papkangizga tegmaydi.

## Bu loyiha qanday yaratilgan

- Kodning katta qismini [Claude Code](https://claude.com/claude-code) (Anthropic) yozdi.
- Muallif talablarni va dizaynni belgiladi, kodning asosiy joylarini tekşirdi, testlar va dastur uning kompyuterida (Debian 13) tekşirildi.
- Dastur faqat öqiydi va heç narsani özgartirmaydi: bu kodda va testlarda körinib turibdi.
- Xato topsangiz, [Issues](https://github.com/nazmiddin255/rclone-report/issues) bölimiga yozing.

## Litsenziya

MIT, [LICENSE](LICENSE) faylida.
<!-- uz:end -->

---

<a name="en"></a>

<p align="center">A Linux tool that draws, in one command, how rclone is connected to your cloud. Read-only: it changes nothing.</p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-Linux%20only-0e1528?logo=linux&logoColor=white" alt="Linux only">
  <img src="https://img.shields.io/badge/license-MIT-378add" alt="MIT">
  <img src="https://img.shields.io/badge/mode-read--only-97c459" alt="Read-only">
  <img src="https://img.shields.io/badge/Built%20with%20Claude%20Code-Reviewed%20by%20the%20author-d97757" alt="Built with Claude Code · Reviewed by the author">
</p>

<p align="center">
  <a href="https://github.com/nazmiddin255/rclone-report/releases/latest/download/rclone-report_1.0.0_all.deb"><img src="https://img.shields.io/badge/Download-.deb-378add?style=for-the-badge&logo=debian&logoColor=white" alt="Download .deb"></a>
  <a href="https://github.com/nazmiddin255/rclone-report/releases/latest/download/rclone-report-1.0.0.tar.gz"><img src="https://img.shields.io/badge/Download-.tar.gz-2a3a63?style=for-the-badge" alt="Download .tar.gz"></a>
  <a href="https://github.com/nazmiddin255/rclone-report/releases"><img src="https://img.shields.io/badge/All-releases-131d38?style=for-the-badge" alt="All releases"></a>
</p>

```bash
sudo apt install ./rclone-report_1.0.0_all.deb
```

## What is it?

`rclone-report` shows at a glance how rclone connects your computer to the cloud:

- which cloud folder is synced with which local folder (`bisync`, `sync`, `copy`, `move`, `mount`);
- whether there is a systemd timer, whether it is enabled, and when it runs next;
- whether the last sync succeeded;
- whether Google Drive uses your own Client ID.

The result is drawn in the terminal or in a small window. The tool only reads and changes nothing.

## Why was it made?

rclone is powerful, but its setup is spread over several places: `rclone.conf`, systemd service and timer files, cron, the bisync cache. To know whether everything works you have to check several commands by hand. This tool collects that information in one place and draws it clearly.

## Who needs it?

- Linux users who connected a cloud with rclone and want a clear overview;
- beginners who are not sure their setup works;
- people helping others debug rclone.

## What you need

- Linux (Debian, Ubuntu and similar);
- rclone;
- for the window (optional): `python3-gi` and `gir1.2-gtk-3.0`.

Not for macOS or Windows: Google ships an official Google Drive app there, so rclone is not needed.

## What it does NOT do

- It does not sync, move or delete files.
- It does not change rclone settings, accounts or systemd.
- It does not show or store tokens, client secrets or passwords (`rclone config show` is never used).
- It does not use the network unless you pass `--online`.
- It does not run in the background: no service, timer or tray icon.

## Why your own Client ID matters

Google cannot give one shared API key to everyone, so the rclone project asks each user to create their own Client ID and Secret. The shared rclone key can be slow and rate-limited. `rclone-report` detects this and warns you.

If the OAuth consent screen stays in "Testing", the token expires after 7 days (`invalid_grant`). Switch it to "In production", and refresh an expired token with `rclone config reconnect REMOTE:`. Details: [rclone Google Drive docs](https://rclone.org/drive/#making-your-own-client-id).

## Install

**.deb package** (Debian, Ubuntu):

```bash
sudo apt install ./rclone-report_1.0.0_all.deb
```

Remove:

```bash
sudo apt remove rclone-report
```

**.tar.gz** (no install, run from the folder):

```bash
tar xzf rclone-report-1.0.0.tar.gz
./rclone-report-1.0.0/rclone-report
```

## Use

```bash
rclone-report              # report in the terminal
rclone-report --gui        # the same report in a window
rclone-report --lang en    # English (or --lang uz)
rclone-report --json       # JSON (no secrets)
rclone-report --ascii      # ASCII characters only
rclone-report --online     # also check the cloud folders exist (read-only)
```

| Status | Meaning | Exit code |
|---|---|---|
| `OK` | All good | 0 |
| `WARN` | Needs attention (e.g. no timer, no own Client ID) | 0 |
| `PROBLEM` | Something is wrong (e.g. the last sync failed) | 1 |
| `NOT CONNECTED` | No cloud connected yet, or rclone is not installed | 2 |

## Screenshots

Terminal (`rclone-report --lang en`):

```
 RCLONE REPORT                                            rclone 1.68.2 · Linux
 Status: OK  (All good)

 CLOUD                                    COMPUTER
 gdrive (Google Drive, own Client ID)
  ├ Linux_Kompyuter/Documents          ⇄  ~/Documents                  ✔
  ├ Linux_Kompyuter/Pictures           ⇄  ~/Pictures                   ✔
  ├ Linux_Kompyuter/Videos             ⇄  ~/Videos                     ✔
  ├ Linux_Kompyuter/Kerakli_hujjatlar  ⇄  ~/Kerakli_hujjatlar          ✔
  └ Linux_Kompyuter/Kerakli_buyruqlar  ⇄  ~/Desktop/Kerakli_buyruqlar  ✔

 Method        : bisync (two-way)
 Timer         : enabled, next 16:43, every 15 min
 Last sync     : success
 Own Client ID : yes
```

<img src="assets/screenshots/terminal-en.png" alt="Terminal" width="640">

Window (`rclone-report --gui`). Connected, partly set up and not connected:

<p>
  <img src="assets/screenshots/gui-connected-en.png" alt="Connected" width="32%">
  <img src="assets/screenshots/gui-partial-en.png" alt="Partly set up" width="32%">
  <img src="assets/screenshots/gui-not-connected-en.png" alt="Not connected" width="32%">
</p>

Screenshots use fake (test) data.

## FAQ

**Will it change my files?**
No. It only reads. Tests check this: the content and timestamps of every file in a fake home folder must be the same before and after a run.

**Can my token or password leak?**
No. From `rclone.conf` only the remote name, its type and yes/no facts are kept. Tests check that fake secrets never appear in the report, the JSON or the window.

**It says "no timer". Is that an error?**
No. It means syncing is manual only. If you want automatic sync, add a systemd timer.

**What if rclone.conf is encrypted?**
The tool cannot read the list of clouds, but it still shows the sync jobs.

**The window does not open.**
Install `sudo apt install python3-gi gir1.2-gtk-3.0`. Without a graphical display (e.g. on a server) the terminal report is shown.

## Safety

- All external commands run from one file (`runner.py`) and only from an allowlist: `rclone version`, `rclone config file`, `rclone listremotes --long`, `systemctl --user show|cat|list-timers|list-unit-files`, `systemctl show`, `crontab -l`, `journalctl --user -u UNIT -n 20 --no-pager`. Anything else raises an error.
- No shell is used; each command gets a 5-second timeout.
- `rclone.conf` is read with our own small parser; `rclone config show` and `rclone config dump` are never used.
- `--online` only runs `rclone lsd REMOTE:PATH --max-depth 0` and prints what it will run first.
- Installing or removing the package runs no scripts and never touches your home folder.

## How this was made

- Most of the code was written by [Claude Code](https://claude.com/claude-code) (Anthropic).
- The author defined the requirements and the design, and reviewed the main parts of the code; the tests and the program were checked on the author's computer (Debian 13).
- The tool only reads and changes nothing: you can see this in the code and in the tests.
- Found a bug? Please open an [issue](https://github.com/nazmiddin255/rclone-report/issues).

## License

MIT, see [LICENSE](LICENSE).
