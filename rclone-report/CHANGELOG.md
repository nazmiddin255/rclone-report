# Changelog

## 1.0.0 (2026-12-04)

### English

- First release.
- Terminal report with `--json`, `--ascii`, `--no-color`, `--lang uz|en` and `--online`.
- GTK 3 window (`--gui`) that shows the same data as the terminal.
- Detects remotes, own Client ID, missing tokens, bisync/sync/copy/move/mount jobs, systemd timers, cron, failed runs and common errors (Safety abort, `invalid_grant`, DNS).
- Read-only: no writes, no secrets, no network unless `--online` is given.
- Built with the help of Claude Code (Anthropic).

### Özbekça

- Birinçi versiya.
- Terminal hisoboti: `--json`, `--ascii`, `--no-color`, `--lang uz|en` va `--online`.
- GTK 3 oynasi (`--gui`): terminal bilan bir xil ma'lumotni körsatadi.
- Bulutlar, şaxsiy Client ID, yöq tokenlar, bisync/sync/copy/move/mount vazifalari, systemd timer, cron, muvaffaqiyatsiz işga tuşişlar va keng tarqalgan xatolarni (Safety abort, `invalid_grant`, DNS) aniqlaydi.
- Faqat öqiydi: heç narsa yozmaydi, sirlarni körsatmaydi, `--online` berilmasa internetga çiqmaydi.
- Claude Code yordamida yaratilgan.
