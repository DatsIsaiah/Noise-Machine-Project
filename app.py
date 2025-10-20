import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main_window import NoiseApp

def main():
    app = NoiseApp()
    app.mainloop()

if __name__ == "__main__":
    main()
