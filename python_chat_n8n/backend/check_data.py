import os

file_path = "data/faq.txt"
if os.path.exists(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
        print(f"✅ File found! Size: {len(content)} characters.")
        print("--- PREVIEW START ---")
        print(content[:500])
        print("--- PREVIEW END ---")
else:
    print("❌ ERROR: data/faq.txt does not exist!")