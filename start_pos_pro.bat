@echo off
REM ==========================================
REM تشغيل تطبيق Flask لنظام نقاط البيع تلقائيًا
REM يتحقق من المكتبات ويسجل كل شيء في log
REM ==========================================

cd /d "%~dp0"

REM تحديد ملف السجل
set LOG_FILE=%~dp0pos_start_log.txt

echo ========================================= > "%LOG_FILE%"
echo تشغيل تطبيق POS - %DATE% %TIME% >> "%LOG_FILE%"
echo ========================================= >> "%LOG_FILE%"

REM ==========================
REM تحديث pip
echo تحديث pip... >> "%LOG_FILE%"
python -m pip install --upgrade pip >> "%LOG_FILE%" 2>&1

REM ==========================
REM التحقق من المكتبات وتثبيتها إذا لم تكن موجودة
for %%p in (flask pandas openpyxl) do (
    python -c "import %%p" 2>nul
    if errorlevel 1 (
        echo المكتبة %%p غير مثبتة، جاري التثبيت... >> "%LOG_FILE%"
        python -m pip install %%p >> "%LOG_FILE%" 2>&1
        if errorlevel 1 (
            echo خطأ في تثبيت %%p >> "%LOG_FILE%"
        ) else (
            echo تم تثبيت %%p بنجاح >> "%LOG_FILE%"
        )
    ) else (
        echo المكتبة %%p مثبتة بالفعل >> "%LOG_FILE%"
    )
)

REM ==========================
REM تشغيل التطبيق Flask في نافذة مصغرة
echo تشغيل التطبيق Flask... >> "%LOG_FILE%"
start "" /min python app.py >> "%LOG_FILE%" 2>&1

echo التطبيق يعمل الآن على http://127.0.0.1:5000 >> "%LOG_FILE%"
echo ------------------------------------------ >> "%LOG_FILE%"
echo تم تشغيل البرنامج بنجاح في الخلفية >> "%LOG_FILE%"
