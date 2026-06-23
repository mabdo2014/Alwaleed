@echo off
echo ===================================================
echo   فحص نسخة Python والتأكد من 3.12
echo ===================================================
python --version > temp_ver.txt 2>&1
set /p pyver=<temp_ver.txt
del temp_ver.txt

echo النسخة الحالية: %pyver%
echo.

echo ===================================================
echo   التحقق من Python 3.12
echo ===================================================
echo %pyver% | find "3.12" >nul
if %errorlevel% neq 0 (
    echo ERROR: يجب تثبيت Python 3.12
    echo يرجى تثبيت Python 3.12 مع تحديد Add to PATH ثم اعادة تشغيل الملف.
    pause
    exit /b
)

echo ===================================================
echo تحديث pip
echo ===================================================
python -m pip install --upgrade pip

echo ===================================================
echo ازالة numpy و pandas القديمة
echo ===================================================
python -m pip uninstall -y numpy pandas

echo ===================================================
echo تثبيت numpy و pandas المتوافقة
echo ===================================================
python -m pip install numpy==1.26.0 pandas==2.1.1

echo ===================================================
echo تثبيت باقي المكتبات من requirements.txt مع XlsxWriter
echo ===================================================
REM اضافة XlsxWriter الى التثبيت
python -m pip install XlsxWriter
python -m pip install -r requirements.txt

echo ===================================================
echo تم التثبيت بنجاح! 
echo تشغيل المشروع الآن...
echo ===================================================

pause
python app.py
