import json, os, shutil

with open('payload/config.json', 'r', encoding='utf-8') as f:
    c = json.load(f)

apk_name = (c.get('apkFileName') or 'MyApp.apk').replace('\n', '').replace('\r', '').strip()
app_title = (str(c.get('appName', 'MyApp')).replace('\n', ' ').replace('\r', ' ').strip()) + ' v' + str(c.get('versionName', '1.0')).strip()

with open('release_notes.md', 'w', encoding='utf-8') as f:
    f.write('<!-- META:' + json.dumps(c, ensure_ascii=False) + ' -->\nBuilt with APK Studio Pro')

shutil.copy2('android_proj/app/build/outputs/apk/debug/app-debug.apk', apk_name)

with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as ef:
    ef.write('APK_NAME=' + apk_name + '\n')
    ef.write('APP_TITLE=' + app_title + '\n')
