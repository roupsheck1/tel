#!/usr/bin/env python3
"""ساخت فایل نشست (session) اینستاگرام برای ربات.

چرا این اسکریپت؟
----------------
ورود مستقیم با پسورد از IPهای دیتاسنتر (مثل GitHub Codespaces) معمولاً با
خطای «Please wait a few minutes» (کد 429) رد می‌شود. با این اسکریپت یک‌بار
از یک IP تمیز وارد می‌شوید؛ فایل نشست ساخته می‌شود و ربات بدون نیاز به
ورود دوباره با پسورد، از همان نشست استفاده می‌کند.

روش ۱ — روی کامپیوتر خودتان (با VPN شخصی روشن):
    pip install instagrapi
    python scripts/make_session.py
    # نام کاربری/رمز به‌صورت امن پرسیده می‌شود؛ خروجی: ig_session.json
    # سپس فایل را در پوشه storage/ کداسپیس آپلود کنید (درگ‌ودراپ در VS Code)

روش ۲ — داخل کداسپیس (از متغیرهای محیطی Codespaces Secrets):
    python scripts/make_session.py --from-env --out storage/ig_session.json
    # اگر با خطای 429 مواجه شد، از روش ۱ استفاده کنید.

دومرحله‌ای (2FA):
    اگر روی اکانت تأیید دومرحله‌ای فعال است، آرگومان «--code 123456» را
    اضافه کنید یا متغیر INSTAGRAM_2FA_CODE را تنظیم کنید.

نکته امنیتی مهم:
    فایل نشست معادلِ دسترسی کامل به اکانت اینستاگرام است. هرگز آن را در
    git کامیت یا با کسی به اشتراک نگذارید (این مخزن عمومی است!).
    پوشه storage/ و الگوی ig_session.json در .gitignore مسدود شده‌اند.
"""
from __future__ import annotations

import argparse
import os
import sys
from getpass import getpass
from pathlib import Path

try:
    from instagrapi import Client
    from instagrapi.exceptions import TwoFactorRequired
except ImportError:
    print("خطا: کتابخانه instagrapi نصب نیست. ابتدا اجرا کنید:  pip install instagrapi")
    sys.exit(2)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="ساخت فایل نشست اینستاگرام برای ربات",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("-u", "--username", default="", help="نام کاربری اینستاگرام")
    p.add_argument("-p", "--password", default="",
                   help="رمز؛ اگر خالی بگذارید به‌صورت امن پرسیده می‌شود (نوشتن در خط فرمان توصیه نمی‌شود)")
    p.add_argument("--code", default="", help="کد تأیید دومرحله‌ای (در صورت فعال بودن 2FA)")
    p.add_argument("--proxy", default="", help="پروکسی؛ مثال: socks5://127.0.0.1:1080")
    p.add_argument("--from-env", action="store_true",
                   help="خواندن نام کاربری/رمز/2FA/پروکسی از متغیرهای محیطی (INSTAGRAM_*, PROXY)")
    p.add_argument("--out", default="ig_session.json",
                   help="مسیر فایل خروجی نشست (پیش‌فرض: ig_session.json)")
    return p.parse_args()


def main() -> int:
    args = parse_args()

    if args.from_env:
        username = os.environ.get("INSTAGRAM_USERNAME", "").strip()
        password = os.environ.get("INSTAGRAM_PASSWORD", "")
        code = os.environ.get("INSTAGRAM_2FA_CODE", "").strip()
        proxy = os.environ.get("PROXY", "").strip() or args.proxy
        if not username or not password:
            print("خطا: متغیرهای محیطی INSTAGRAM_USERNAME / INSTAGRAM_PASSWORD تنظیم نشده‌اند.")
            return 2
    else:
        username = (args.username or input("نام کاربری اینستاگرام: ")).strip()
        password = args.password or getpass("رمز اینستاگرام (نمایش داده نمی‌شود): ")
        code = (args.code or "").strip()
        proxy = (args.proxy or "").strip()

    cl = Client()
    cl.delay_range = [2, 6]  # تأخیر تصادفی برای کاهش ریسک محدودسازی (مشابه app/instagram/client.py)
    if proxy:
        cl.set_proxy(proxy)

    print(f"در حال ورود به اینستاگرام با «{username}» ... (ممکن است تا یک دقیقه طول بکشد)")
    try:
        cl.login(username, password)
    except TwoFactorRequired:
        if not code:
            print("این اکانت دومرحله‌ای دارد. دوباره با آرگومان «--code کد-۶رقمی» اجرا کنید"
                  " یا متغیر INSTAGRAM_2FA_CODE را تنظیم کنید.")
            return 3
        try:
            cl.login(username, password, verification_code=code)
        except Exception as e:
            print(f"ورود با کد دومرحله‌ای ناموفق بود: {e}")
            return 1
    except Exception as e:
        print(f"ورود ناموفق بود: {e}")
        msg = str(e).lower()
        if "wait a few minutes" in msg or "429" in msg:
            print("محدودیت 429 برای این IP فعال است. دو راه‌حل:")
            print("  ۱) چند ساعت صبر کنید و از کامپیوتر خودتان با VPN شخصی اجرا کنید (روش ۱ در راهنمای اسکریپت).")
            print("  ۲) اگر پروکسی ثابت/VPS دارید، با آرگومان «--proxy آدرس» اجرا کنید.")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cl.dump_settings(str(out))

    print("ورود موفق بود و نشست ذخیره شد.")
    print(f"   شناسه کاربر: {cl.user_id}")
    print(f"   فایل نشست:  {out.resolve()}")
    if out.parent.name != "storage":
        print("گام بعد: این فایل را در پوشه storage/ کداسپیس آپلود کنید"
              " (در VS Code با درگ‌ودراپ) و سپس ربات را اجرا کنید.")
    else:
        print("گام بعد: اجرای ربات:   tmux new -s bot   سپس   python -m app.main")
    return 0


if __name__ == "__main__":
    sys.exit(main())
