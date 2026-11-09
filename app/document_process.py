import os
import resource
import sys

if __name__ == "__main__":
    operation, source, *destination = sys.argv[1:]
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    if operation == "info" and not destination:
        arguments = ["pdfinfo", source]
    elif operation == "render" and len(destination) == 1:
        arguments = ["pdftoppm", "-f", "1", "-l", "20", "-scale-to", "1600", "-jpeg", "-jpegopt", "quality=85", source, destination[0]]
    else:
        raise SystemExit(2)
    binary = "/usr/bin/" + arguments[0]
    os.execvp(binary if os.path.isfile(binary) else arguments[0], arguments)
