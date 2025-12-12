import logging
from queueflow import BackendScope, InMemoryBackend, Producer, Transform, Consumer

logging.basicConfig(level=logging.INFO)

def main() -> None:
    backend = InMemoryBackend()

    with BackendScope(backend):
        pipe = (
            Producer("numbers", source=lambda: range(1, 6))
            >> Transform("square", fn=lambda x: x * x)
            >> Consumer("printer", fn=lambda x: print(f"out={x}"))
        )

        with pipe:
            pipe.join(timeout=5.0)

        pipe2 = (
            Consumer("printer2", fn=lambda x: print(f"out2={x}"))
            << Transform("inc", fn=lambda x: x + 1)
            << Producer("numbers2", source=lambda: range(10, 13))
        )

        with pipe2:
            pipe2.join(timeout=5.0)

if __name__ == "__main__":
    main()
