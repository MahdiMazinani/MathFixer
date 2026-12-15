# MathFixer 2.5.0

[2.5 setup and verification / نصب و آزمون](docs/VERIFICATION-2.5.md) · [Verification 2.4 / آزمون نسخهٔ ۲.۴](docs/VERIFICATION-2.4.md) · [DOCX 184](examples/word-184.docx)

## اصلاح فرمول واقعی، عیب‌یابی پروژه LaTeX و اعتبارسنجی سند علمی

**MathFixer فرمول‌های نوشته‌شده در Word و پروژه‌های LaTeX را پیدا می‌کند، فقط خطاهای نحوی مطمئن را اصلاح می‌کند، فرمول‌های Word را به Office Math واقعی تبدیل می‌کند، خروجی را اعتبارسنجی می‌کند و برای هر تصمیم گزارش قبل/بعد می‌سازد.** مخاطب آن دانشجو، پژوهشگر، نویسنده پایان‌نامه، ویراستار علمی و واحد پشتیبانی دانشگاه است؛ نه فقط برنامه‌نویس.

[دانلود آخرین نسخه ویندوز](https://github.com/MahdiMazinani/MathFixer/releases/latest) · [English README](README.md) · [امنیت](SECURITY.md) · [معماری](docs/ARCHITECTURE.md)

![رابط دسکتاپ MathFixer](assets/home-fa-25.png)

## شروع کار با نسخهٔ ۲.۵

از «انتخاب فایل» برای سند، «تبدیل یک فرمول» برای متن و «فرمول از تصویر» برای عکس استفاده کنید. در پنجرهٔ تبدیل، گزینه‌های کپی LaTeX، UnicodeMath و کپی بومی Word در «سایر قالب‌ها» هستند. برای بازبینی موارد مشابه، منوی «عملیات ردیف» را باز کنید.

با Ctrl+Shift+M «تبدیل سریع فرمول» را باز کنید. متن، MathML، خروجی متنی MathType یا تصویر یک فرمول چاپی را بچسبانید. فایل تصویر را می‌توانید بکشید و رها کنید. برای عکس صفحه در ویندوز از Win+Shift+S و سپس Ctrl+V در کادر اول استفاده کنید. تشخیص عکس محلی است. پیش از کپی، متن قابل ویرایش را با عکس تطبیق دهید. ۱۵ فرمول آخر که کپی یا درج کرده‌اید تا بستن برنامه در حافظه می‌مانند. «پاک کردن سابقه» آن فهرست را خالی می‌کند.

برای درج معادلهٔ قابل ویرایش، سند را در Word ویندوز باز کنید، بدون انتخاب متن روی محل مورد نظر کلیک کنید و «درج در Word» را بزنید. برنامه سند فعال را ذخیره نمی‌کند. «کپی بومی Word» از خود Word برای کپی معادله استفاده می‌کند. این دو گزینه به Word دسکتاپ و Pandoc نیاز دارند. «کپی برای Word» با Ctrl+Enter قالب MathML را همراه متن خطی کپی می‌کند. اگر متن ساده چسبانده شد، با Alt+= کادر معادله بسازید، UnicodeMath یا LaTeX را متناسب با دکمهٔ کپی انتخاب کنید و Professional را بزنید.

در «ظاهر فرمول» قلم ریاضی نصب‌شده، اندازه و رنگ فرمول‌های جدید را انتخاب کنید. قلم و فاصلهٔ نهایی به Word وابسته‌اند. برای اصلاح گروهی، یک مورد را ویرایش و «اعمال ویرایش روی مشابه‌ها» را بزنید. تعداد را تأیید و پیش از ذخیره ردیف‌ها را بازبینی کنید. فقط موارد قابل مشاهده با فرمول یکسان پس از اصلاح اولیه و سطح بررسی یکسان پیشنهاد می‌شوند.

در فهرست فایل‌ها، سند تبدیل‌شده را انتخاب کنید و از منوی «بیشتر» گزینهٔ «مقایسهٔ فایل انتخابی با خروجی» را بزنید. گزارش محلی شامل تصویر کامل صفحه‌ها است. آن را در پوشه‌ای خصوصی نگه دارید. برای تبدیل Word به PDF به Word یا LibreOffice نیاز دارید. برای DOCM فقط Word پشتیبانی می‌شود. بررسی روزانهٔ نسخه در GitHub اختیاری و در ابتدا خاموش است. این بررسی فایلی ارسال نمی‌کند و نصب خودکار ندارد.

در ویندوز، همهٔ فایل‌های ZIP را از حالت فشرده خارج کنید. پوشهٔ ‎_internal را کنار MathFixer.exe نگه دارید. نسخهٔ جایگزین پایتون پوشهٔ runtime دارد. در بازبینی می‌توانید متن، نشانی یا قالب را جست‌وجو کنید. «حفظ اصل» تغییر یک ردیف را کنار می‌گذارد. برای بازگرداندن آن در سند، خروجی تازه‌ای از ورودی اصلی بسازید. تأیید گروهی به پیشنهادهای یکسان و هم‌سطح در ردیف‌های نمایان محدود است. موارد پرخطر را جداگانه بررسی کنید. در لینوکس و مک می‌توانید بستهٔ پایتون را همراه با وابستگی‌های رابط گرافیکی و Pandoc نصب کنید.

۱. نمونهٔ examples/academic-fa.docx را به برنامه اضافه کنید و «فقط اسکن» را بزنید. هیچ خروجی‌ای ساخته نمی‌شود.

۲. روی ردیف دوبار کلیک کنید. متن اطراف فرمول، نشانی، دلیل تغییر و پیش‌نمایش محلی را بررسی کنید. عبارت انتخاب‌شده را در کادر پایین ویرایش کنید. اندازه و فونت پیش‌نمایش ممکن است با Word فرق کند.

۳. تیک موارد دلخواه را بزنید و ذخیره کنید. «اعمال موارد تأییدشده» را بزنید. انتخاب هر سند مستقل است. در اسناد بازبینی‌نشده فقط موارد خودکار اعمال می‌شوند. در نمونهٔ فارسی، هفت فرمول خودکار و دو مورد نیازمند بازبینی هستند.

۴. «اسکن و اصلاح فایل‌ها» مسیر سریع است. فرمول‌های حدسی و موارد مبهم تا تأیید شما حفظ می‌شوند. «لغو پردازش» صف را متوقف می‌کند. فایل‌هایی که ذخیره شده‌اند باقی می‌مانند. درخواست شبکه‌ای شروع‌شده ممکن است تا پایان مهلت منتظر بماند.

۵. در «تنظیمات» می‌توانید خروجی، پردازش پروژه و تحلیل اختیاری را تنظیم کنید. «مقایسهٔ اسناد» در نوار کناری قرار دارد. برای اسناد چندفایلی فقط فایل اصلی را اضافه کنید. حالت پروژه در شروع برنامه خاموش است. برای خروجی پروژه یک پوشهٔ خالی خارج از پوشهٔ ورودی در نظر بگیرید.

۶. در حالت تک‌فایل، فصل‌های دیگر فقط تحلیل می‌شوند. برای آزمایش حالت پروژه، examples/paper/main.tex را انتخاب کنید. برای ساخت PDF این نمونه، XeLaTeX لازم است.

**محدودهٔ اعتبارسنجی** برنامه ساختار سند و بخش‌های بیرون فرمول را بررسی می‌کند. صحت علمی و شکل نهایی فرمول‌ها را بازبینی کنید. فقط نواحی ریاضی پشتیبانی‌شده در TEX اصلاح می‌شوند. دستورهای سفارشی پیچیده ممکن است نیاز به بازبینی دستی داشته باشند.

## کار اصلی برنامه در یک تصویر

سمت چپ چیزی است که معمولاً داخل مقاله یا پایان‌نامه دیده می‌شود: LaTeX خام، جداکننده خراب یا UnicodeMath که مثل متن عادی در Word مانده است. سمت راست نتیجه مورد انتظار است: فرمول واقعی ریاضی در همان سند، بدون جابه‌جایی متن، جدول، تصویر، استایل و Reference.

![تبدیل چند فرمول علمی سنگین توسط MathFixer](assets/before-after.svg)

MathFixer بازنویس عمومی متن نیست. وظیفه اصلی آن **اصلاح فرمول و سند علمی همراه با مدرک تغییرات** است.

## برای هر فایل از کدام مسیر استفاده کنیم؟

| ورودی شما | مسیر مناسب | خروجی اصلی |
|---|---|---|
| فایل Word دارای LaTeX یا UnicodeMath | دکمهٔ یک‌مرحله‌ای «اسکن و اصلاح فایل‌ها» | Word با چیدمان حفظ‌شده و فرمول Office Math |
| یک فایل `.tex` | دکمهٔ یک‌مرحله‌ای «اسکن و اصلاح فایل‌ها» | کپی TEX اصلاح‌شده و گزارش |
| پایان‌نامه LaTeX چندفایلی | حالت «اصلاح کل پروژه» | کپی پروژه همراه با اصلاح فایل‌های include‌شده |
| تبدیل پروژه Word به LaTeX | Project conversion | فایل TEX و پوشه استخراج‌شده `media/` |
| تبدیل پروژه LaTeX به Word | Project conversion | DOCX با استفاده از تصاویر پروژه |
| PDF قبل و بعد | مقایسه PDFها | تصویر اختلاف هر صفحه و گزارش عددی |
| ارسال گزارش برای استاد/ویراستار | Review bundle | فایل آفلاین `.mfxreview`؛ بدون متن منبع در حالت پیش‌فرض |

## نصب در ویندوز بدون Python

### نسخه قابل‌حمل

1. وارد صفحه [آخرین Release](https://github.com/MahdiMazinani/MathFixer/releases/latest) شوید.
2. فایل `MathFixer-Windows-Portable.zip` را دانلود کنید.
3. ZIP را کامل Extract کنید.
4. روی `MathFixer.exe` دوبار کلیک کنید.

Python و Pandoc داخل این بسته قرار دارند. برنامه را مستقیم از داخل ZIP اجرا نکنید.

### نسخه نصب‌شونده

اگر Release شامل `MathFixer-Setup.exe` بود، آن را دانلود و نصب کنید. Installer فقط زمانی امضای Authenticode دارد که مالک پروژه certificate امضای کد را تنظیم کرده باشد. در نسخه بدون امضا ممکن است SmartScreen هشدار دهد؛ قبل از اجرا checksum و منبع دانلود را بررسی کنید.

### بررسی سالم بودن دانلود

هر Release فایل `SHA256SUMS.txt` دارد:

```powershell
Get-FileHash .\MathFixer-Windows-Portable.zip -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

هش فایل دانلودشده باید دقیقاً با مقدار نوشته‌شده برای همان نام فایل برابر باشد.

## اصول بازبینی

- خودکار یعنی فرمول صریح و کامل با تبدیل مشخص. نیازمند بازبینی یعنی فرمول حدسی، یونیکد یا چندخطی. مبهم یعنی ترمیم ساختاری پیشنهادی که ممکن است معنی را تغییر دهد.
- تبدیل اتمیک با اولین خطای تبدیل از انتشار سند ناقص جلوگیری می‌کند. با غیرفعال کردن آن، فرمول‌های ناموفق به شکل اولیه باقی می‌مانند. وضعیت هر مورد در JSON و HTML ثبت می‌شود.
- نام‌گذاری خروجی‌ها برای سند، PDF و گزارش‌ها مشترک است. حتی با فعال بودن جایگزینی، فقط پروژهٔ قبلیِ همین منبع که دست‌نخورده باشد قابل جایگزینی است.
- برای تأیید مورد خاص در خط فرمان، شناسهٔ candidate_id را از گزارش اسکن بردارید و در دستور convert از گزینهٔ --approve استفاده کنید.

## MathFixer با Word چه می‌کند؟

برنامه document اصلی، header، footer، footnote، endnote و بخش‌های پشتیبانی‌شده Word را اسکن می‌کند. هر فرمول به‌صورت fragment جدا توسط Pandoc به OMML تبدیل می‌شود. Pandoc کل فایل Word را از نو نمی‌سازد.

اعتبارسنجی خروجی کنترل می‌کند که:

- فایل‌های داخلی بسته Word بی‌دلیل کم یا زیاد نشده باشند؛
- بخش‌های تغییرنکرده بایت‌به‌بایت ثابت مانده باشند؛
- متن عادی اطراف فرمول جابه‌جا نشده باشد؛
- جدول، drawing، relationship و section سالم باشند؛
- تعداد Math objectهای جدید با تعداد تبدیل موفق برابر باشد.

فرمول نمایشی به `m:oMathPara` و فرمول داخل متن به Office Math inline تبدیل می‌شود.

## تحلیل پروژه LaTeX چندفایلی

وقتی main TEX را باز می‌کنید، MathFixer یک index محدود و امن می‌سازد. فقط includeهای نسبی که داخل ریشه پروژه باشند خوانده می‌شوند. مسیر absolute یا `../` خارج از پروژه به‌عنوان خطا گزارش می‌شود و خوانده نمی‌شود.

بررسی‌های پروژه‌ای:

- فایل include‌شده مفقود یا ناامن؛
- citation در همه BibTeXهای declareشده؛
- reference مفقود و label تکراری در همه فایل‌ها؛
- محل دقیق هر repair در فایل و خط؛
- package مفقود، آکولاد نامتعادل و محیط table خراب؛
- تشخیص فایل فعال در log تو‌در‌توی TeX؛
- مشکلات xepersian، فونت و bidi؛
- الزامات template adapter کاربر؛
- diagnosticهای pluginهای Python.

حداکثر تعداد فایل و حجم کل source محدود است تا include graph خراب یا مخرب باعث پردازش بی‌نهایت نشود.

## حالت پایان‌نامه فارسی

این حالت موارد رایج زیر را بررسی می‌کند:

- گردش‌کار XeLaTeX؛
- تنظیم `xepersian`؛
- فونت فارسی و لاتین؛
- محیط‌های راست‌به‌چپ و چپ‌به‌راست؛
- citation و reference مفقود؛
- حضور class/style قالبی که کاربر فراهم کرده است.

در رابط گرافیکی برای قواعد اختصاصی، فایل JSON قالب دانشگاه را انتخاب کنید. نام‌های قدیمی فقط برای سازگاری API و خط فرمان باقی مانده‌اند.

### ساخت adapter برای قالب خودتان

فایل [نمونه adapter](examples/template-adapter.example.json) را کپی و ویرایش کنید:

```json
{
  "name": "My University Thesis Template",
  "version": "1.0.0",
  "api_version": "2.0",
  "profile": "custom-university",
  "engine": "xelatex",
  "required_files": ["university-thesis.cls"],
  "required_commands": ["\\universitytitle", "\\supervisor"]
}
```

```bash
mathfixer scan thesis/main.tex --template-adapter adapter.json --json scan.json
mathfixer project-repair thesis/main.tex thesis-fixed --template-adapter adapter.json --report
```

Adapter داده‌محور است و امکان اجرای کد دلخواه ندارد.

## PDF و مقایسه بصری

برای Word، ابتدا Microsoft Word در ویندوز و سپس LibreOffice امتحان می‌شود. هر موتور در رابط گرافیکی سقف ۴۵ ثانیه دارد و در timeout همراه با child process متوقف می‌شود. اگر هر دو ناموفق باشند، DOCX اعتبارسنجی‌شده باقی می‌ماند و ردیف سند «تکمیل شد با هشدار» را نشان می‌دهد. تبدیل DOCM به PDF فقط با Word و غیرفعال‌سازی اجباری VBA مجاز است. تبدیل DOCM با LibreOffice عمداً رد می‌شود. PDF فایل TEX به XeLaTeX نیاز دارد.

برای مقایسه، «مقایسه PDFها» را بزنید، PDF اصلی و اصلاح‌شده و پوشه خروجی را انتخاب کنید. برنامه:

- همه صفحه‌ها را render می‌کند؛
- تعداد و ابعاد صفحه را مقایسه می‌کند؛
- نسبت اختلاف پیکسل را محاسبه می‌کند؛
- برای هر صفحه heatmap قرمز می‌سازد؛
- `visual-comparison.json` را ذخیره می‌کند.

```bash
mathfixer pdf-compare original.pdf repaired.pdf pdf-diff --dpi 120 --tolerance 0.002
```

این ابزار وجود تغییر بصری را نشان می‌دهد، نه درست‌بودن علمی آن را.

## تبدیل پروژه همراه با media

### Word به LaTeX

```bash
mathfixer project-convert thesis.docx thesis-latex
```

خروجی شامل TEX مستقل و پوشه `media/` است. خروجی ابتدا در staging ساخته و سپس اتمیک منتشر می‌شود. پوشه غیرخالی فقط با `--overwrite` جایگزین می‌شود.

### LaTeX به Word

```bash
mathfixer project-convert thesis/main.tex thesis.docx
mathfixer project-convert thesis/main.tex thesis.docx --reference-docx university-style.docx
```

ریشه پروژه به‌عنوان resource path در اختیار Pandoc قرار می‌گیرد تا تصاویر محلی پیدا شوند. DOCX قبل از انتشار اعتبارسنجی می‌شود.

هیچ تبدیل بین Word و LaTeX برای همه macroها، floatها، bibliography styleها و classهای سفارشی کاملاً lossless نیست. source اصلی را نگه دارید و خروجی را بازبینی کنید.

## هوش مصنوعی اختیاری و خصوصی

AI فقط توضیح و پیشنهاد می‌دهد و هیچ تغییری را خودکار اعمال نمی‌کند. انتخابگر GUI به‌صورت صریح روی «خاموش — پیشنهادشده» قرار دارد؛ در این حالت هیچ درخواست AI ساخته نمی‌شود و repair قطعی بدون اینترنت کار می‌کند. انتخاب OpenAI، provider سازگار یا Ollama فقط روی TEX اثر دارد و ممکن است تا timeout نودثانیه‌ای منتظر بماند.

### OpenAI

```powershell
$env:OPENAI_API_KEY="your-key"
$env:MATHFIXER_AI_MODEL="gpt-5-mini"
```

در GUI گزینه OpenAI را انتخاب کنید یا:

```bash
mathfixer scan thesis.tex --ai-provider openai
```

### endpoint خصوصی سازگار با OpenAI

```powershell
$env:MATHFIXER_AI_ENDPOINT="https://ai.example.edu/v1/chat/completions"
$env:MATHFIXER_AI_MODEL="institution-model"
$env:MATHFIXER_AI_API_KEY="private-key"
```

```bash
mathfixer scan thesis.tex --ai-provider openai-compatible
```

endpoint راه‌دور باید HTTPS باشد. HTTP فقط برای localhost یا IP خصوصی پذیرفته می‌شود.

### Ollama محلی

```powershell
$env:MATHFIXER_AI_ENDPOINT="http://127.0.0.1:11434/api/generate"
$env:MATHFIXER_AI_MODEL="qwen2.5-coder:7b"
```

```bash
mathfixer scan thesis.tex --ai-provider ollama
```

کلیدها در تنظیمات برنامه ذخیره نمی‌شوند و فقط از environment خوانده می‌شوند.

## همکاری اختیاری و آفلاین

MathFixer حساب cloud اجباری ندارد. از گزارش JSON یک بسته بازبینی آفلاین بسازید:

```bash
mathfixer review-bundle thesis.report.json review.mfxreview
```

source پیش‌فرض داخل بسته نیست. افزودن source نیازمند consent صریح است:

```bash
mathfixer review-bundle thesis.report.json review.mfxreview --include-source thesis.tex
```

API پایتون client اختیاری برای backend خصوصی کاربر نیز دارد؛ این repository ادعا نمی‌کند سرویس cloud عمومی MathFixer را میزبانی می‌کند.

## معنی فایل‌های خروجی

| فایل | کاربرد |
|---|---|
| `*_mathfixed.docx` | Word اعتبارسنجی‌شده با فرمول‌های native |
| `*_mathfixed.tex` | کپی TEX اصلاح‌شده |
| `*_mathfixed_project/` | کپی پروژه چندفایلی اصلاح‌شده |
| `*.report.html` | گزارش خوانای تغییرات و هشدارها |
| `*.report.json` | audit فنی قابل پردازش |
| `*.pdf` | PDF اختیاری و اعتبارسنجی‌شده |
| `page-###-diff.png` | تصویر اختلاف بصری صفحه |
| `visual-comparison.json` | اعداد مقایسه PDF |
| `*.mfxreview` | بسته قابل‌حمل بازبینی |

## امنیت و حریم خصوصی

- DOCX/DOCM یک ZIP غیرقابل‌اعتماد محسوب می‌شود.
- DTD، external entity و شبکه XML غیرفعال است.
- ZIP تکراری، رمزگذاری‌شده، بیش‌ازحد فشرده یا بزرگ رد می‌شود.
- include پروژه اجازه خروج از root را ندارد.
- VBA فایل DOCM توسط MathFixer اجرا نمی‌شود.
- AI و collaboration فقط با انتخاب صریح کاربر فعال می‌شوند.
- source بدون consent داخل review bundle قرار نمی‌گیرد.
- انتشار خروجی تا حد ممکن اتمیک است.

برای استقرار server حتماً [SECURITY.md](SECURITY.md) را بخوانید.

## محدودیت‌هایی که باید بدانید

MathFixer این کارها را انجام نمی‌دهد:

- جایگزینی خودکار تصویر یا شیء باینری MathType در سند (تصویر یا خروجی MathML یا TeX را در تبدیل سریع وارد کنید)،
- ساخت citation یا منبع علمی جعلی؛
- تضمین معنای علمی فرمول؛
- بازنویسی خودکار متن پایان‌نامه؛
- اجرای VBA یا کد دلخواه adapter؛
- توزیع قالب رسمی دانشگاه؛
- تضمین round-trip کامل همه قابلیت‌های Word/LaTeX؛
- ارائه cloud عمومی اجباری.

موارد مبهم باید توسط انسان بررسی شوند.

## رفع اشکال سریع

| مشکل | راه بررسی |
|---|---|
| Pandoc پیدا نشد | نسخه Portable را اجرا کنید یا Pandoc نصب و `mathfixer doctor` را اجرا کنید |
| هیچ فرمولی پیدا نشد | Balanced را امتحان کنید؛ Aggressive فقط با بازبینی |
| false positive زیاد است | Safe و delimiterهای صریح را انتخاب کنید |
| بار اول تبدیل ناموفق شد | روی «بازبینی انتخاب‌شده» بزنید؛ برنامه پس از خطا اسکن بازیابی را خودکار انجام می‌دهد. موارد اشتباه را غیرفعال یا اصلاح و دوباره اجرا کنید |
| روی مرحله Pandoc یا تبدیل فرمول مانده | نسخه 2.0.3 کل این مرحله را حداکثر پس از ۴۵ ثانیه متوقف می‌کند. اگر نسخه قدیمی بیشتر منتظر ماند، آن را ببندید، آخرین Release را نصب و دوباره امتحان کنید. فایل اصلی تغییر نکرده است |
| روی تبدیل نزدیک ۹۰٪ مانده | PDF در حال اجراست؛ هر موتور حداکثر ۴۵ ثانیه فرصت دارد. در شکست، Word معتبر با هشدار ذخیره می‌شود |
| PDF ساخته نشد | Word/LibreOffice برای DOCX یا XeLaTeX برای TEX را نصب کنید؛ خروجی Word را از «باز کردن خروجی» بردارید |
| DOCM PDF رد شد | روی Windows از Microsoft Word استفاده کنید |
| AI کار نمی‌کند | provider و environment variableها را بررسی کنید؛ repair عادی مستقل است |
| include ناامن است | فایل را داخل root پروژه ببرید و مسیر relative بدهید |
| citation اشتباه missing است | `.bib` صحیح را با `\bibliography` یا `\addbibresource` معرفی کنید |
| SmartScreen هشدار می‌دهد | SHA-256 را بررسی کنید؛ اعتماد عمومی به certificate نیاز دارد |
| خروجی وجود دارد یا هر تلاش دوباره ناموفق است | نسخه 2.0.4 یا جدیدتر را نصب کنید؛ با خاموش‌بودن replace، برنامه خروجی قبلی را نگه می‌دارد و خودکار خروجی شماره‌دار می‌سازد |
| خطای `Text-preservation check failed` برای یک پاراگراف | نسخه 2.0.5 یا جدیدتر را نصب کنید. نسخه‌های قبلی اگر پیش از فرمول لینک، Smart Tag یا Track Changes وجود داشت، ممکن بود محل فرمول را اشتباه محاسبه کنند؛ فایل اصلی در تمام حالت‌ها محافظت شده و تغییر نکرده است |
| حالت غیراتمیک پس از رد یک فرمول پیچیده باز هم متوقف می‌شود | نسخه 2.0.6 یا جدیدتر را نصب کنید؛ فرمول ردشده دست‌نخورده می‌ماند، فرمول‌های امن تبدیل می‌شوند و خروجی معتبر همراه هشدار ساخته می‌شود |
| تعداد زیادی فرمول معتبر به‌عنوان Run پیچیدهٔ Word رد می‌شوند | نسخهٔ 2.0.7 یا جدیدتر را نصب کنید؛ نشانگرهای خودکار غلط‌یابی و صفحه‌بندی Word دیگر مانع تبدیل امن به فرمول بومی نمی‌شوند |
| Google Docs خروجی را باز می‌کند اما Microsoft Word خطا می‌دهد | نسخهٔ 2.0.8 یا جدیدتر را نصب کنید. نسخه‌های قبلی ممکن بود فرمول نمایشی Office Math را بیرون از پاراگراف الزامی Word قرار دهند؛ نسخهٔ 2.0.8 تمام OMML را داخل `w:p` نگه می‌دارد و خروجی ناسازگار را اصلاً منتشر نمی‌کند |

## نمونه‌های خط فرمان

```bash
mathfixer doctor

mathfixer scan thesis.docx --mode balanced --json word-scan.json
mathfixer scan thesis/main.tex --json latex-scan.json

mathfixer convert article.docx --report --pdf
mathfixer convert chapter.tex --report

mathfixer project-repair thesis/main.tex thesis-fixed --report --pdf

mathfixer project-convert thesis.docx thesis-latex
mathfixer project-convert thesis/main.tex thesis.docx --reference-docx style.docx

mathfixer pdf-compare before.pdf after.pdf pdf-diff

mathfixer plugins
mathfixer plugins --template-adapter adapter.json

mathfixer review-bundle thesis.report.json thesis-review.mfxreview
```

برای گزینه‌های هر دستور از `mathfixer <command> --help` استفاده کنید.

## API عمومی نسخه ۲

```python
from mathfixer import API_VERSION, DetectionMode, repair, scan
from mathfixer.features.pdf_compare import compare_pdfs
from mathfixer.features.project_conversion import word_to_latex_project

report = scan("thesis/main.tex", thesis_profile="generic")
for finding in report.findings:
    print(finding.file, finding.line, finding.code, finding.message)

repair(
    "article.docx",
    "article_mathfixed.docx",
    mode=DetectionMode.BALANCED,
)

word_to_latex_project("article.docx", "article-latex")
visual = compare_pdfs("before.pdf", "after.pdf", "pdf-diff")
print(API_VERSION, visual.passed, visual.changed_ratio)
```

## Plugin SDK نسخه ۲

pluginهای Python با entry point گروه `mathfixer.plugins` منتشر می‌شوند و فقط diagnostic برمی‌گردانند:

```python
from mathfixer.plugins import PluginContext, PluginDiagnostic

class MyPlugin:
    name = "my-lab-rules"
    version = "1.0.0"
    api_version = "2.0"

    def analyze(self, context: PluginContext) -> list[PluginDiagnostic]:
        return [
            PluginDiagnostic(
                code="LAB_POLICY",
                message="Example diagnostic",
                suggestion="Explain a verifiable action",
                file=context.main_file.name,
                plugin=self.name,
            )
        ]
```

SDK امکان نوشتن مستقیم source را به plugin نمی‌دهد. plugin خراب یا ناسازگار به finding جدا تبدیل می‌شود و برنامه را crash نمی‌کند.

## نصب برای توسعه‌دهنده

```bash
git clone https://github.com/MahdiMazinani/MathFixer.git
cd MathFixer
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[gui,dev]"
mathfixer doctor
mathfixer-gui
```

اگر editable install انجام نداده‌اید، تست را با `PYTHONPATH=src` اجرا کنید.

```bash
ruff check .
python -m compileall -q src
python -m unittest discover -s tests -v
```

CI روی Windows و Linux و Python 3.10 تا 3.12 اجرا می‌شود و GUI smoke، CodeQL و build Release را هم دارد.

### ساخت نسخه ویندوز

```powershell
.\scripts\build_windows.ps1 -Python python
.\scripts\build_installer.ps1 -Version 2.5.0
```

برای امضا مسیر PFX و password را به `build_installer.ps1` بدهید. GitHub Actions از secretهای `MATHFIXER_CERTIFICATE_BASE64` و `MATHFIXER_CERTIFICATE_PASSWORD` استفاده می‌کند. بدون آن‌ها Installer صادقانه unsigned است.

## وضعیت نسخه‌ها

- **محدوده 1.3:** پروژه چندفایلی، محل دقیق log، template adapter، regression بصری PDF و integration نصب/امضا.
- **محدوده 2.0:** Plugin SDK و API پایدار، تبدیل دوطرفه پروژه با media، AI محلی/خصوصی و collaboration اختیاری.
- **اصلاح پایداری 2.0.3:** سقف قطعی Pandoc، حفظ workerهای GUI، نمایش مرحله پردازش و تست تبدیل با EXE نهایی.
- **اصلاح سازگاری Microsoft Word در 2.0.8:** فرمول نمایشی OMML داخل `w:p` می‌ماند و کنترل سخت‌گیرانه پیش از انتشار اجرا می‌شود.
- **اصلاح نشانگرهای Word در 2.0.7:** نشانگرهای خودکار غلط‌یابی و صفحه‌بندی دیگر باعث رد فرمول‌های معتبرِ تقسیم‌شده میان Runهای عادی نمی‌شوند.
- **اصلاح حالت غیراتمیک در 2.0.6:** فرمول پیچیده ردشده حفظ می‌شود، تبدیل فرمول‌های امن ادامه می‌یابد و خروجی معتبر ساخته می‌شود.
- **اصلاح حفظ متن Word در 2.0.5:** محاسبه هماهنگ موقعیت کنار لینک‌ها و Track Changes و توضیح فارسی توقف ایمن.
- **اصلاح خروجی 2.0.4:** نام‌گذاری شماره‌دار بدون برخورد و نمایش مستقیم دلیل فارسی خطا.

جزئیات در [CHANGELOG.md](CHANGELOG.md) و [ROADMAP.md](docs/ROADMAP.md) ثبت شده است.

## مجوز

MathFixer تحت MIT منتشر می‌شود. Pandoc داخل بسته همچنان GPL-2.0-or-later است و توزیع‌کننده باید [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) را رعایت کند. قالب دانشگاه و plugin شخص ثالث مجوز مستقل خود را دارد.
