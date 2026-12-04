#!/usr/bin/env python3
"""ساخت فایل نشست (session) اینستاگرام برای ربات.

چرا این اسکریپت؟
----------------
ورود مستقیم با پسورد از IPهای دیتاسنتر (GitHub Codespaces/Azure، اکثر VPNهای
اشتراکی و IPهای پرتکرار) با خطای «Instagram did not return the password
encryption key» یا «Please wait a few minutes» (429) رد می‌شود — اینستاگرام
پیش از مرحلهٔ پسورد، جریان ورود را برای این IPها نمی‌بازد.

راه‌حل مطمئن (روش ۱ — توصیه‌شده): ورود با کوکی sessionid مرورگر
    ۱) در مرورگر (با VPN روشن) وارد instagram.com شوید (اکانت ربات).
    ۲) کلید F12 → تب Application (کروم) یا Storage (فایرفاکس)
       → Cookies → https://www.instagram.com → مقدار «sessionid» را کپی کنید.
    ۳) اجرا:  python scripts/make_session.py --sessionid
       و جای خالی، مقدار کپی‌شده را Paste کنید (نمایش داده نمی‌شود).
    ۴) فایل ig_session.json ساخته می‌شود؛ آن را در پوشه storage/ کداسپیس
       آپلود کنید (درگ‌ودراپ در VS Code). ربات تا یک دقیقه بعد خودش وصل می‌شود.

روش ۲ — ورود با نام کاربری/رمز (اگر IP تمیز دارید):
    python scripts/make_session.py
    # نام کاربری/رمز پرسیده می‌شود؛ در صورت 2FA: --code 123456

روش ۳ — داخل کداسپیس از Codespaces Secrets:
    python scripts/make_session.py --from-env --out storage/ig_session.json
    # (اگر IP دیتاسنتر بلاک باشد، با خطای encryption key رد می‌شود → روش ۱)

هشدارهای امنیتی مهم:
- فایل نشست و مقدار sessionid «معادل دسترسی کامل به اکانت» هستند؛ هرگز
  کامیت نکنید، در چت/issue نفرستید و با کسی به اشتراک نگذارید.
- بعد از ساخت نشست، از آن مرورگر «Log out» نزنید (خارج‌شدن، sessionid را
  باطل می‌کند). دکمه «Log out of all devices» در تنظیمات هم همین‌طور.
- پوشه storage/ و الگوی ig_session.json در .gitignore مسدود شده‌اند.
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
    p.add_argument("--sessionid", action="store_true",
                   help="ورود با کوکی sessionid مرورگر (روش توصیه‌شده وقتی ورود با پسورد بلاک است)")
    p.add_argument("-u", "--username", default="", help="نام کاربری اینستاگرام (روش رمز)")
    p.add_argument("-p", "--password", default="",
                   help="رمز؛ اگر خالی بگذارید به‌صورت امن پرسیده می‌شود")
    p.add_argument("--code", default="", help="کد تأیید دومرحله‌ای (در صورت فعال بودن 2FA)")
    p.add_argument("--proxy", default="", help="پروکسی؛ مثال: socks5://127.0.0.1:1080")
    p.add_argument("--from-env", action="store_true",
                   help="خواندن تنظیمات از متغیرهای محیطی "
                        "(INSTAGRAM_SESSIONID یا INSTAGRAM_USERNAME/INSTAGRAM_PASSWORD/INSTAGRAM_2FA_CODE/PROXY)")
    p.add_argument("--out", default="ig_session.json",
                   help="مسیر فایل خروجی نشست (پیش‌فرض: ig_session.json)")
    return p.parse_args()


def finalize(cl: Client, out: Path) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    cl.dump_settings(str(out))
    print()
    print("ورود موفق بود و نشست ذخیره شد.")
    print(f"   کاربر:      {cl.username}  (شناسه: {cl.user_id})")
    print(f"   فایل نشست:  {out.resolve()}")
    if out.parent.name != "storage":
        print("گام بعد: این فایل را در پوشه storage/ کداسپیس آپلود کنید (درگ‌ودراپ در VS Code)")
        print("         ربات تا ~۱ دقیقه بعد خودش اینستاگرام را وصل می‌کند (بدون نیاز به ری‌استارت).")
    else:
        print("ربات همین مسیر را می‌خواند؛ اگر در حال اجراست تا ~۱ دقیقه وصل می‌شود.")
    return 0


def login_with_sessionid(cl: Client, sessionid: str) -> int:
    sessionid = sessionid.strip().strip('"').strip("'")
    if len(sessionid) < 30 or not sessionid[:1].isdigit():
        print("خطا: مقدار sessionid معتبر به نظر نمی‌رسد (باید رشته‌ای بلند باشد که با رقم شروع می‌شود).")
        print("راهنما: F12 در instagram.com → Application/Storage → Cookies → sessionid → مقدار ستون Value")
        return 2
    print("در حال ورود با sessionid ...")
    try:
        cl.login_by_sessionid(sessionid)
    except Exception as e:
        print(f"ورود با sessionid ناموفق بود: {e}")
        print("احتمال‌ها: کوکی اشتباه کپی شده، در مرورگر از اکانت خارج شده‌اید،")
        print("یا اینستاگرام نشست را باطل کرده — دوباره در مرورگر وارد شوید و sessionid تازه بگیرید.")
        return 1
    return -1  # موفق؛ ادامه در finalize


def main() -> int:
    args = parse_args()
    cl = Client()
    cl.delay_range = [2, 6]  # تأخیر تصادفی برای کاهش ریسک محدودسازی (مشابه app/instagram/client.py)

    if args.from_env:
        proxy = os.environ.get("PROXY", "").strip() or args.proxy
        if proxy:
            cl.set_proxy(proxy)
        sid = os.environ.get("INSTAGRAM_SESSIONID", "").strip()
        if sid:
            r = login_with_sessionid(cl, sid)
            return finalize(cl, Path(args.out)) if r == -1 else r
        username = os.environ.get("INSTAGRAM_USERNAME", "").strip()
        password = os.environ.get("INSTAGRAM_PASSWORD", "")
        code = os.environ.get("INSTAGRAM_2FA_CODE", "").strip()
        if not username or not password:
            print("خطا: INSTAGRAM_SESSIONID یا INSTAGRAM_USERNAME/INSTAGRAM_PASSWORD تنظیم نشده‌اند.")
            return 2
    elif args.sessionid:
        sid = getpass("مقدار کوکی sessionid را Paste کنید (نمایش داده نمی‌شود): ")
        r = login_with_sessionid(cl, sid)
        return finalize(cl, Path(args.out)) if r == -1 else r
    else:
        username = (args.username or input("نام کاربری اینستاگرام: ")).strip()
        password = args.password or getpass("رمز اینستاگرام (نمایش داده نمی‌شود): ")
        code = (args.code or "").strip()
        proxy = (args.proxy or "").strip()
        if proxy:
            cl.set_proxy(proxy)

    # --- روش رمز ---
    print(f"در حال ورود به اینستاگرام با «{username}» ... (ممکن است تا یک دقیقه طول بکشد)")
    try:
        cl.login(username, password)
    except TwoFactorRequired:
        if not code:
            print("این اکانت دومرحله‌ای دارد. دوباره با «--code کد-۶رقمی» اجرا کنید یا INSTAGRAM_2FA_CODE را تنظیم کنید.")
            return 3
        try:
            cl.login(username, password, verification_code=code)
        except Exception as e:
            print(f"ورود با کد دومرحله‌ای ناموفق بود: {e}")
            return 1
    except Exception as e:
        print(f"ورود ناموفق بود: {e}")
        msg = str(e).lower()
        if "encryption key" in msg or "wait a few minutes" in msg or "429" in msg:
            print()
            print("اینستاگرام جریان ورود با پسورد را برای این IP باز نکرده است.")
            print("راه مطمئن: روش sessionid — در مرورگر وارد instagram.com شوید، سپس:")
            print("   python scripts/make_session.py --sessionid")
        return 1
    return finalize(cl, Path(args.out))


if __name__ == "__main__":
    sys.exit(main())
