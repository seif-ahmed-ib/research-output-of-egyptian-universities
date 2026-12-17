# الخطوات الباقية لتسليم Project 23

> **Archived:** Historical pre-submission instructions. Do not execute them against the current release. Use the root README instead.

> الـ ZIP ده فيه الكود كله + ROR + Wikipedia في `data\raw`. **مفيهوش ملفات OpenAlex/Crossref** (787 ملف) لأنها على جهاز Seif. الخطوات من 1 لـ 7 على جهاز Seif، لأن عنده البيانات الحقيقية.

## أ) على جهاز Seif (فيه البيانات الحقيقية)

1. فك `Project23_complete_code.zip` في مكان مؤقت **مش فوق مجلد المشروع الشغال**. انسخ منه فوق المجلد القديم الملفات دي بس: `src\`, `tests\`, `docs\`, `.gitignore`, `.gitattributes`, `manual_matches.csv`. **ما تنسخش `config.yaml` ولا `.env` ولا `data\`.**
2. افتح CMD في مجلد المشروع:
   ```
   .venv\Scripts\activate
   python -m pytest -q tests
   ```
   لازم تطلع `46 passed`.
3. Rawda تراجع الأربع صفوف في `manual_matches.csv` على ror.org (Deraya ← `05252fg05`، والتلاتة التانيين فاضيين). بعدها Find and Replace في Notepad للنص `PENDING-TEAM-CONFIRMATION (drafted by Claude)` باسمها **لو راجعتهم فعلًا**.
4. شغل الـ pipeline كله:
   ```
   python -m src.pipeline
   ```
   حوالي 15 دقيقة. المفروض اللوج يقول `matching {'accepted': 67, 'unmatched': 43, 'rejected': 1}` وآخره `published 11 tables to data/final`.
5. افتح `reports\validation_report.md`: لازم `Critical failures: none`.
6. جرب أوامر المناقشة:
   ```
   python -m src.pipeline trace --random 3 --seed 5
   python -m src.pipeline collect --sample 10
   ```
   الـ sample محتاج `.env` فيه المفتاح والإيميل، وما تبعتوش لحد.
7. افتح `README.md` الجديد وراجعه: السنة `2025` (مش `2025-2025`) وأرقام الجدول.

## ب) قبل التسليم (الفريق كله)

8. **رقم الفريق:** غيّر `XX` لرقم فريقكم في (أ) اسم المجلد `team_XX_research_output_egyptian_universities`، (ب) `team_number` في `config.yaml`، (ج) `DSC_412_Group-Project_Cover_Sheet` (ملء الغلاف).
9. **Zewail City وAASTMT:** قرار فريق. الافتراضي إنهم بره الـ72 (مكتوب في Limitations). لو عاوزينهم: ضيفوا IDs (`04w5f4y88` و`0004vyj87`) في `include_ror_ids` في `config.yaml`، وصفين في `manual_matches.csv`، واعملوا rerun.
10. **كل عضو يفهم ملفاته**: `docs\DEFENSE_GUIDE_AR.md` فيه أسئلة المناقشة لكل ملف. لازم كل واحد يقدر يشرح ملفاته من غير مساعدة.
11. **`schedule.md`**: راجعوه، والتواريخ لازم تبقى حقيقية.

## ج) Git (لو هتسلموا على GitHub)

12. كل عضو، مرة واحدة على جهازه: `git lfs install`.
13. `.gitignore` بيستبعد `data\interim\` (ملفاتها كبيرة وبتتبني من `data\raw`)، و`.gitattributes` بيحط `data\final\works.csv` (137MB) في Git LFS.
14. كل عضو يعمل commit لملفاته من حسابه هو بتاريخ حقيقي. **ما تكتبوش commits باسم حد تاني، وما تعدلوش تاريخ commits موجودة، وما تعملوش force push.**
15. اتأكد إن `.env` مش مرفوع: `git status` ما يطلعش `.env`. لو المفتاح اتبعت لأي حد قبل كده، اعمل مفتاح جديد من OpenAlex.

## د) ملف التسليم (ZIP)

16. من CMD (مكان أعلى من مجلد المشروع):
    ```
    tar -a -c -f team_XX_final.zip --exclude=.venv --exclude=.env --exclude=__pycache__ --exclude=.pytest_cache --exclude=team_XX_research_output_egyptian_universities/data/interim team_XX_research_output_egyptian_universities
    ```
    ده بياخد `data\raw` كامل (787 ملف OpenAlex/Crossref + ROR + Wikipedia) و`data\final` والتقارير. `data\interim` مستبعدة (أكتر من 1GB) وبتتبني تاني بأمر `python -m src.pipeline`.
17. **اتأكد إن `.env` مش جوه الـ ZIP** (لازم يطلع سطر `.env.example` بس، مش `.env`):
    ```
    tar -tf team_XX_final.zip | findstr /i "\.env"
    ```
18. فك الـ ZIP في مكان تاني، واعمل `python -m src.pipeline` منه للتأكد إنه شغال من غير إنترنت وفيه `raw files verified: 787`.

## هـ) ممنوعات
- ما تحطش المفتاح أو الإيميل في Git أو ZIP أو شات.
- ما تغيرش ولا تمسح ملفات `data\raw` (الـ SHA-256 هيفشل).
- ما تبعتش بيانات `SYNTHETIC` (الـ demo) على إنها نتايج بحث.
