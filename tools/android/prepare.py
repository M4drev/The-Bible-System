"""Prepara o projeto gerado pelo Tauri; dependências Android ficam fora do Git."""
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request
import zipfile
import io
import stat

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'src-tauri/target/android-runtime'
LOCK = Path(__file__).with_name('dependencies.json')
GEN = ROOT / 'src-tauri/gen/android'


def fetch(item):
    path = CACHE / item['file']
    if not path.exists():
        print('Baixando', item['file'], flush=True)
        temporary = path.with_suffix('.partial')
        with urllib.request.urlopen(item['url'], timeout=90) as source, temporary.open('wb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        temporary.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
        raise ValueError(f'Checksum incorreto: {path.name}')
    return path


def extract(archive, destination):
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            target = destination / entry.filename
            if not target.resolve().is_relative_to(destination.resolve()):
                raise ValueError('Arquivo fora do pacote Android.')
            if target.is_symlink():
                target.unlink()
            if stat.S_ISLNK(entry.external_attr >> 16):
                link = source.read(entry).decode('utf-8')
                if Path(link).is_absolute() or not (target.parent / link).resolve().is_relative_to(destination.resolve()):
                    raise ValueError('Link fora do pacote Android.')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(link)
            else:
                source.extract(entry, destination)


def main():
    if not GEN.exists():
        raise SystemExit('Execute cargo tauri android init antes de preparar o APK.')
    CACHE.mkdir(parents=True, exist_ok=True)
    package = CACHE / 'package'
    shutil.rmtree(package, ignore_errors=True)
    package.mkdir()
    native = GEN / 'app/src/main/jniLibs/arm64-v8a'
    native.mkdir(parents=True, exist_ok=True)
    for item in json.loads(LOCK.read_text()):
        path = fetch(item)
        if item['kind'] == 'aar':
            with zipfile.ZipFile(path) as aar:
                for name in aar.namelist():
                    if not name.startswith('jni/arm64-v8a/') or name.endswith('/'):
                        continue
                    if name.endswith('.zip.so'):
                        extract(io.BytesIO(aar.read(name)), package)
                    else:
                        (native / Path(name).name).write_bytes(aar.read(name))
        else:
            with zipfile.ZipFile(path) as wheel:
                if item['kind'] == 'wheel':
                    extract(path, package / 'usr/lib/python3.12/site-packages')
                else:
                    for name in wheel.namelist():
                        if name.endswith('.so'):
                            (package / 'usr/lib' / Path(name).name).write_bytes(wheel.read(name))
    core = package / 'material-extraction/material_extraction'
    shutil.copytree(ROOT / 'tools/material-extraction/material_extraction', core,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    # Fontconfig deve consultar fontes empacotadas, sem depender das fontes do telefone.
    fonts = package / 'fonts'
    shutil.copytree(core / 'fonts', fonts)
    noto = Path('/usr/share/fonts/google-noto/NotoSans-Regular.ttf')
    if not noto.exists():
        matches = list(Path('/usr/share/fonts').rglob('NotoSans-Regular.ttf'))
        if not matches:
            raise SystemExit('Instale Noto Sans para empacotar a fonte das legendas.')
        noto = matches[0]
    shutil.copy2(noto, fonts / noto.name)
    shutil.copy2(Path('/usr/share/licenses/google-noto-fonts-common/LICENSE'), fonts / 'Noto-OFL.txt')
    assets = GEN / 'app/src/main/assets'
    assets.mkdir(parents=True, exist_ok=True)
    archive = assets / 'tbs-runtime.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as output:
        links = {}
        for path in sorted(package.rglob('*')):
            if path.is_symlink():
                links[str(path.relative_to(package))] = str(path.readlink())
            elif path.is_file():
                entry = zipfile.ZipInfo(str(path.relative_to(package)), (2026, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                with path.open('rb') as source, output.open(entry, 'w') as destination:
                    shutil.copyfileobj(source, destination, 1024 * 1024)
        entry = zipfile.ZipInfo('runtime-links.json', (2026, 1, 1, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        output.writestr(entry, json.dumps(links, sort_keys=True))
    (assets / 'tbs-runtime.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest())
    sources = GEN / 'app/src/main/java/org/thebiblesystem/app'
    sources.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / 'src-tauri/android').glob('*.kt'):
        shutil.copy2(path, sources / path.name)
    gradle = GEN / 'app/build.gradle.kts'
    text = gradle.read_text()
    extra = '\napply(from = file("../../../android/app.gradle.kts"))\n'
    if extra.strip() not in text:
        gradle.write_text(text + extra)
    manifest = GEN / 'app/src/main/AndroidManifest.xml'
    text = manifest.read_text()
    if 'android:extractNativeLibs=' not in text:
        text = text.replace('<application', '<application android:extractNativeLibs="true"')
    if 'NativeJobService' not in text:
        text = text.replace('</application>', '<service android:name=".NativeJobService" android:exported="false" android:foregroundServiceType="dataSync" /></application>')
        text = text.replace('<application', '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" /><uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" /><uses-permission android:name="android.permission.WAKE_LOCK" /><application')
    # Somente transporte de arquivos locais em loopback; HTTPS continua obrigatório fora dele.
    text = text.replace('android:usesCleartextTraffic="${usesCleartextTraffic}"', 'android:networkSecurityConfig="@xml/network_security_config"')
    manifest.write_text(text)
    xml = GEN / 'app/src/main/res/xml/network_security_config.xml'
    xml.write_text('<network-security-config><base-config cleartextTrafficPermitted="false"/><domain-config cleartextTrafficPermitted="true"><domain>127.0.0.1</domain><domain>localhost</domain></domain-config></network-security-config>')
    values = GEN / 'app/src/debug/res/values'
    values.mkdir(parents=True, exist_ok=True)
    (values / 'app_name.xml').write_text('<resources><string name="app_name">The Bible System · Android</string><string name="main_activity_title">The Bible System · Android</string></resources>')
    print('Runtime e integração Android preparados.', flush=True)


if __name__ == '__main__':
    main()
