import sys
import os
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

from dulwich import porcelain

token = sys.argv[1] if len(sys.argv) > 1 else os.getenv("GITHUB_TOKEN")

if not token:
    print("USAGE: py push_branch.py <YOUR_GITHUB_PERSONAL_ACCESS_TOKEN>")
    sys.exit(1)

repo_url = f"https://{token}@github.com/Ikromjon0102/te_report_bot.git"

try:
    print("Pushing branch 'home_version' to https://github.com/Ikromjon0102/te_report_bot.git...")
    porcelain.push(".", repo_url, "refs/heads/home_version")
    print("✅ Muvaffaqiyatli 'home_version' branch'iga push qilindi!")
except Exception as e:
    print(f"❌ Push qilishda xatolik: {e}")
