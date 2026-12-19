"""PyInstaller entry point for portable packages."""
import sys
if "--self-test" in sys.argv:
    from modo_filme.detector import System
    from modo_filme.profiles import generate
    assert "tone-mapping=spline" in generate(System(vulkan=True), "AMD").config()
    import tkinter
    print("Modo Filme: self-test OK")
else:
    from modo_filme.ui import main
    main()
