"""Kurulu programın girişi (uygulama/__main__.py ile aynı iş)."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from uygulama.ana import main
    main()
