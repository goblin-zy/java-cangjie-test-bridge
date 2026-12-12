import sys
from jtcc import main
if __name__ == '__main__':
    sys.argv.insert(1, 'contexts')
    raise SystemExit(main())
