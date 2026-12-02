# Sport Fit

Android va iOS uchun mashg'ulot ilovasi (Python + Flet).

## Kompyuterda sinash

```bash
pip install flet==0.28.3
flet run
```

## Android APK

Variant 1 (eng oson): GitHub'ga yuklang, `Actions` bo'limida **Build Sport Fit** ishga tushiring.
Tugagach `sportfit-android-apk` artefaktidan APK yuklab oling va telefonga o'rnating.

Variant 2 (o'zingizning kompyuteringizda, Android SDK va JDK 17 bilan):

```bash
flet build apk
```

APK `build/apk/` papkasida chiqadi.

## iOS

Faqat macOS va Xcode bilan:

```bash
flet build ipa
```

iPhone'ga o'rnatish uchun Apple Developer hisobi kerak.

## Fayllar

- `main.py` — ekranlar, navigatsiya, taymer, fayl tanlash
- `rig.py` — 3D tana animatsiyasi (Canvas)
- `workouts.py` — mashqlar va harakat ketma-ketligi
- `i18n.py` — ru / en / kaa matnlari
- `calories.py` — ovqat fotosidan taxminiy kaloriya (ANTHROPIC_API_KEY kerak)
