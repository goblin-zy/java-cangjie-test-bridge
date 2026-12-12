import sys
from jtcc import main
if __name__ == '__main__':
    sys.argv.insert(1, 'analyze')
    raise SystemExit(main())
