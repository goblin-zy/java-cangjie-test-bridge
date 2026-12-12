import sys
from jtcc_v03 import main
if __name__=='__main__':
    sys.argv.insert(1,'accept-fragment')
    raise SystemExit(main())
