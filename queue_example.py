import logging
from queueflow import Producer, Transform, Consumer, InMemoryBackend, TracingBackend, BackendScope


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)-18s | %(message)s",
        datefmt="%H:%M:%S",
    )


def traced_producer(name: str, iterable):
    log = logging.getLogger("FLOW.PRODUCER")

    def source():
        log.info("[%s] init source()", name)
        for x in iterable:
            log.info("[%s] emit %r", name, x)
            yield x
        log.info("[%s] done (end of stream)", name)

    return Producer(name, source=source)


def traced_transform(name: str, fn):
    log = logging.getLogger("FLOW.TRANSFORM")

    def wrapped(x):
        y = fn(x)
        log.info("[%s] map %r -> %r", name, x, y)
        return y

    return Transform(name, fn=wrapped)


def traced_consumer(name: str, fn):
    log = logging.getLogger("FLOW.CONSUMER")

    def wrapped(x):
        log.info("[%s] recv %r", name, x)
        fn(x)
        log.info("[%s] ack (done)", name)

    return Consumer(name, fn=wrapped)


def main():
    setup_logging()
    backend = TracingBackend(InMemoryBackend())

    log = logging.getLogger("DEMO")
    log.info("Boot demo")
    log.info("Select backend via BackendScope(...)")

    with BackendScope(backend):
        log.info("Declare pipeline topology with >>")
        pipe = (
            traced_producer("productor", range(3))
            >> traced_transform("transformador", lambda x: x + 100)
            >> traced_consumer("consumidor", lambda x: print(f"OUT={x}"))
        )

        log.info("Start pipeline runtime (threads + channels)")
        with pipe:
            log.info("Wait for completion (join)")
            pipe.join(timeout=5.0)

    log.info("Demo finished")


if __name__ == "__main__":
    main()
