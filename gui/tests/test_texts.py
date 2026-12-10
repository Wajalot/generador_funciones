import errno
import socket

import serial

from ibgenp import texts as t
from ibgenp.link import GeneratorFullError
from ibgenp.protocol import CounterStatus, ErrorReply, OutputMode, OutputStatus, ProtocolError
from ibgenp.texts import Target


def test_output_as_on_the_board():
    running = t.describe_output(OutputStatus(1000.0, 50.0, OutputMode.CONTINUOUS, 0, 0))
    assert running == t.OutputTexts("En marcha", "1,00000 kHz", "Ciclo de trabajo 50,00 %")
    burst = t.describe_output(OutputStatus(75.0, 50.0, OutputMode.BURST, 1234, 1_000_000))
    assert burst.detail == "Ráfaga 1.234 de 1.000.000"
    assert t.describe_output(OutputStatus(75.0, 50.0, OutputMode.STOPPED, 450, 450)).state == "Parada"


def test_input_as_on_the_board():
    i = t.describe_input(CounterStatus(12_345_678, 998.52, 50.0, True))
    assert i.frequency == "Entrada 998,520 Hz"
    assert i.duty == "Ciclo de trabajo 50,00 %"
    assert i.total == "Total 12.345.678 pulsos"
    assert t.describe_input(CounterStatus(0, 40000.0, None, True)).duty == "Ciclo de trabajo: hasta 2 kHz"
    none = t.describe_input(CounterStatus(1, None, None, False))
    assert none.frequency == "Entrada: sin señal"
    assert none.duty == ""
    assert none.total == "Total 1 pulso"
    assert t.describe_input(CounterStatus(0, None, None, False)).total == "Total 0 pulsos"


def test_errors_in_plain_words():
    assert "párala" in t.explain_error(ErrorReply("BUSY", "FREQ"))
    assert "entre 0 y 100 %" in t.explain_error(ErrorReply("BADARGS", "BURST"))
    assert "4 conexiones" in t.explain_error(ErrorReply("FULL", ""))
    assert t.explain_error(ErrorReply("TOOLONG", "")) == "El generador contestó: ERR TOOLONG"


def test_network_failures_say_what_to_check():
    refused = ConnectionRefusedError("refused")
    assert "red del laboratorio" in t.explain_link_failure(refused, Target.LAB, t.LAB_HOST)
    assert t.FALLBACK_SSID in t.explain_link_failure(refused, Target.FALLBACK, t.FALLBACK_HOST)
    assert "4 conexiones" in t.explain_link_failure(GeneratorFullError(), Target.LAB, t.LAB_HOST)
    assert "IP" in t.explain_link_failure(socket.gaierror(), Target.OTHER, "generador")
    assert "Escribe la dirección" in t.explain_link_failure(refused, Target.OTHER, "")
    assert "no es el generador" in t.explain_link_failure(ProtocolError("x"), Target.LAB, t.LAB_HOST)
    timeout = t.explain_link_failure(TimeoutError(), Target.LAB, t.LAB_HOST)
    assert "No se llega" in timeout


def test_usb_failures_say_what_to_check():
    # pyserial wraps open()'s OSError in a SerialException with the same errno.
    def opening(code):
        return serial.SerialException(code, "could not open port")
    port = "/dev/ttyUSB0"
    assert "dialout" in t.explain_link_failure(opening(errno.EACCES), Target.USB, port)
    assert "enchufada" in t.explain_link_failure(opening(errno.ENOENT), Target.USB, port)
    assert "otro programa" in t.explain_link_failure(opening(errno.EAGAIN), Target.USB, port)
    assert "otro programa" in t.explain_link_failure(opening(errno.EBUSY), Target.USB, port)
    assert "no contesta" in t.explain_link_failure(TimeoutError(), Target.USB, port)
    assert "Elige el puerto" in t.explain_link_failure(TimeoutError(), Target.USB, "")


def test_hosts():
    assert t.host_for(Target.LAB, "x") == "10.50.0.11"
    assert t.host_for(Target.FALLBACK, "x") == "192.168.4.1"
    assert t.host_for(Target.OTHER, " 10.50.0.99 ") == "10.50.0.99"
