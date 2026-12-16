"""Build a self-contained Python zipapp. SDK and CV libraries come from Go2."""
from pathlib import Path
import argparse
import zipfile

root = Path(__file__).resolve().parents[1]


def build(path):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr('__main__.py', 'from tap_go2.client import main\nraise SystemExit(main())\n')
        for name in ('__init__.py','__main__.py','client.py','sensors.py','executor.py'):
            out.write(root/'tap_go2'/name, 'tap_go2/'+name)
        for name in ('reader.py','camera.py'):
            out.write(root/name, 'tap_go2/'+name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
