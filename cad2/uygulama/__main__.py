import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()      # kurulu programda alt süreçler aynı .exe ile açılır
    from uygulama.ana import main
    main()
