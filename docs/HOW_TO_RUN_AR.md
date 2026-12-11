# تشغيل مشروع 23 على Windows CMD

## ١. التجهيز والتحقق

فك حزمة المشروع في فولدر جديد. لو `.venv` موجودة وجاهزة في النسخة المحلية استخدمها زي ما هي. لو بتنقل المشروع لجهاز جديد حضّر بيئة Python 3.11 وشغّل الأوامر دي من جذر المشروع.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m pytest -q
```

نتيجة النسخة النهائية على Python 3.11.9 كانت **63 passed** و`No broken requirements found`.

## ٢. إعادة إنشاء الإصدار أوفلاين

النسخة بتتولد من ملفات `data\raw` المسجلة في الـmanifest. اشتغل في نسخة جديدة وقت العرض، وسيب ملفات الـCSV مقفولة في Excel قبل إعادة النشر. الأمر الأول يراجع بصمات الملفات، والتاني يشغل المراحل من أولها لآخرها.

```cmd
.venv\Scripts\python.exe -m src.pipeline stage verify_raw
.venv\Scripts\python.exe -m src.pipeline
```

راجع `reports\validation_report.md` و`reports\row_count_reconciliation.csv` و`reports\auxiliary_joins.csv`. الإصدار المعتمد طلع 11 جدول و23 تحقق ناجح، ونتيجة المطابقة 67 قبول و43 بدون مطابق وحالة استبعاد واحدة. الخمس قرارات اليدوية موثقة في `manual_matches.csv`، وإثراء الست أسماء العربية في `university_arabic_names.csv`.

## ٣. العرض والتتبّع

```cmd
.venv\Scripts\python.exe dashboard.py --open
.venv\Scripts\python.exe -m src.pipeline trace --random 3 --seed 5
.venv\Scripts\python.exe -m src.pipeline trace --key W-c0938466442b6d49
```

شغّل أوامر التتبّع في نافذة CMD ثانية لو نافذة السيرفر مفتوحة. ممكن تبدأ من `START_DASHBOARD.bat`. من Presentation استخدم السهمين للتنقل، وزر Fullscreen للتكبير. المثال التاني في الأوامر له سجلات فعلية من OpenAlex وCrossref. اتبع [الدليل المعتمد للمناقشة](TEAM_MEMBER_DEFENSE_GUIDE_AR.md).

## ٤. تجربة الجمع المعزولة

```cmd
.venv\Scripts\python.exe -m pytest -q -k "controlled_acquisition_demo or robots_disallow"
```

الاختبارات تستخدم ردود محاكاة من غير إنترنت أو مفاتيح. لو الممتحن طلب عينة مباشرة والفريق وافق على استخدام الاتصال والمفاتيح، `collect --sample 10` يكتب في `sample_run` خارج أرشيف الإصدار. احتفظ بملف `.env` على جهازك. اقرأ [أدلة المصادر](SOURCE_ACQUISITION_EVIDENCE.md) و[تعليمات التسليم](FINAL_SUBMISSION_CHECKLIST.md).
