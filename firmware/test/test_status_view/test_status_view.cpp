#include <unity.h>

#include <string>

#include "StatusView.h"

void test_grouped() {
    TEST_ASSERT_EQUAL_STRING("0", formatGrouped(0).c_str());
    TEST_ASSERT_EQUAL_STRING("999", formatGrouped(999).c_str());
    TEST_ASSERT_EQUAL_STRING("1.000", formatGrouped(1000).c_str());
    TEST_ASSERT_EQUAL_STRING("30.001", formatGrouped(30001).c_str());
    TEST_ASSERT_EQUAL_STRING("1.000.000", formatGrouped(1000000).c_str());
    TEST_ASSERT_EQUAL_STRING("18.446.744.073.709.551.615", formatGrouped(UINT64_MAX).c_str());
}

void test_frequency_six_digits() {
    TEST_ASSERT_EQUAL_STRING("0,10000 Hz", formatFrequency(0.1).c_str());
    TEST_ASSERT_EQUAL_STRING("0,75000 Hz", formatFrequency(0.75).c_str());
    TEST_ASSERT_EQUAL_STRING("7,50000 Hz", formatFrequency(7.5).c_str());
    TEST_ASSERT_EQUAL_STRING("37,5004 Hz", formatFrequency(37.5004).c_str());
    TEST_ASSERT_EQUAL_STRING("225,002 Hz", formatFrequency(225.0023).c_str());
    TEST_ASSERT_EQUAL_STRING("1,00000 kHz", formatFrequency(1000.0).c_str());
    TEST_ASSERT_EQUAL_STRING("1,79986 kHz", formatFrequency(1799.856).c_str());
    TEST_ASSERT_EQUAL_STRING("33,3333 kHz", formatFrequency(33333.3333).c_str());
    TEST_ASSERT_EQUAL_STRING("40,0000 kHz", formatFrequency(40000.0).c_str());
    TEST_ASSERT_EQUAL_STRING("512,000 kHz", formatFrequency(512000.0).c_str());
    TEST_ASSERT_EQUAL_STRING("4,00000 MHz", formatFrequency(4e6).c_str());
}

void test_frequency_rounding_carries() {
    TEST_ASSERT_EQUAL_STRING("10,0000 Hz", formatFrequency(9.999996).c_str());
    TEST_ASSERT_EQUAL_STRING("100,000 Hz", formatFrequency(99.99996).c_str());
    TEST_ASSERT_EQUAL_STRING("1,00000 kHz", formatFrequency(999.9996).c_str());
    TEST_ASSERT_EQUAL_STRING("1,00000 MHz", formatFrequency(999999.6).c_str());
}

void test_frequency_nonsense() {
    TEST_ASSERT_EQUAL_STRING("0 Hz", formatFrequency(0.0).c_str());
    TEST_ASSERT_EQUAL_STRING("0 Hz", formatFrequency(-5.0).c_str());
    TEST_ASSERT_EQUAL_STRING("0 Hz", formatFrequency(NAN).c_str());
}

void test_percent() {
    TEST_ASSERT_EQUAL_STRING("50,00 %", formatPercent(50.0).c_str());
    TEST_ASSERT_EQUAL_STRING("33,30 %", formatPercent(33.3).c_str());
    TEST_ASSERT_EQUAL_STRING("0,00 %", formatPercent(0.0).c_str());
    TEST_ASSERT_EQUAL_STRING("100,00 %", formatPercent(100.0).c_str());
}

namespace {
StatusSnapshot running() {
    StatusSnapshot s;
    s.output = OutputState::Running;
    s.frequencyHz = 1000.0;
    s.dutyPercent = 50.0;
    s.counterTotal = 12345678;
    s.counterValid = true;
    s.counterHz = 998.52;
    s.counterDutyValid = true;
    s.counterDutyPercent = 50.0;
    s.lab = LabNetwork::Joined;
    s.labIp = "10.50.0.11";
    s.apSsid = "generador-4238";
    s.apIp = "192.168.4.1";
    return s;
}
} // namespace

void test_running_lines() {
    const StatusLines l = describeStatus(running());
    TEST_ASSERT_EQUAL(static_cast<int>(OutputState::Running), static_cast<int>(l.output));
    TEST_ASSERT_EQUAL_STRING("1,00000 kHz", l.frequency.c_str());
    TEST_ASSERT_EQUAL_STRING("Ciclo de trabajo 50,00 %", l.outputDetail.c_str());
    TEST_ASSERT_EQUAL_STRING("Entrada 998,520 Hz", l.inputFrequency.c_str());
    TEST_ASSERT_EQUAL_STRING("Ciclo de trabajo 50,00 %", l.inputDuty.c_str());
    TEST_ASSERT_EQUAL_STRING("Total 12.345.678 pulsos", l.total.c_str());
    TEST_ASSERT_EQUAL_STRING("IP 10.50.0.11", l.network.c_str());
}

void test_burst_and_stopped() {
    StatusSnapshot s = running();
    s.output = OutputState::Burst;
    s.burstDone = 1234;
    s.burstTotal = 1000000;
    const StatusLines burst = describeStatus(s);
    TEST_ASSERT_EQUAL(static_cast<int>(OutputState::Burst), static_cast<int>(burst.output));
    TEST_ASSERT_EQUAL_STRING("Ráfaga 1.234 de 1.000.000", burst.outputDetail.c_str());
    s.output = OutputState::Stopped;
    const StatusLines stopped = describeStatus(s);
    TEST_ASSERT_EQUAL(static_cast<int>(OutputState::Stopped), static_cast<int>(stopped.output));
    TEST_ASSERT_EQUAL_STRING("Ciclo de trabajo 50,00 %", stopped.outputDetail.c_str());
}

void test_input_without_duty_or_signal() {
    StatusSnapshot s = running();
    s.counterHz = 40000.0;
    s.counterDutyValid = false;
    TEST_ASSERT_EQUAL_STRING("Entrada 40,0000 kHz", describeStatus(s).inputFrequency.c_str());
    TEST_ASSERT_EQUAL_STRING("Ciclo de trabajo: hasta 2 kHz", describeStatus(s).inputDuty.c_str());
    s.counterValid = false;
    TEST_ASSERT_EQUAL_STRING("Entrada: sin señal", describeStatus(s).inputFrequency.c_str());
    TEST_ASSERT_EQUAL_STRING("", describeStatus(s).inputDuty.c_str());
    s.counterTotal = 1;
    TEST_ASSERT_EQUAL_STRING("Total 1 pulso", describeStatus(s).total.c_str());
    s.counterTotal = 0;
    TEST_ASSERT_EQUAL_STRING("Total 0 pulsos", describeStatus(s).total.c_str());
}

void test_network_lines() {
    StatusSnapshot s = running();
    s.tcpClients = 1;
    TEST_ASSERT_EQUAL_STRING("IP 10.50.0.11 · 1 cliente", describeStatus(s).network.c_str());
    s.tcpClients = 2;
    TEST_ASSERT_EQUAL_STRING("IP 10.50.0.11 · 2 clientes", describeStatus(s).network.c_str());
    s.apOn = true;  // joined while someone is still on the fallback
    TEST_ASSERT_EQUAL_STRING("IP 10.50.0.11 · 2 clientes · respaldo", describeStatus(s).network.c_str());
    s.lab = LabNetwork::Joining;
    s.tcpClients = 0;
    TEST_ASSERT_EQUAL_STRING("Respaldo generador-4238 · IP 192.168.4.1", describeStatus(s).network.c_str());
    s.apOn = false;
    TEST_ASSERT_EQUAL_STRING("Buscando la red...", describeStatus(s).network.c_str());
    s.lab = LabNetwork::Off;
    TEST_ASSERT_EQUAL_STRING("Sin WiFi", describeStatus(s).network.c_str());
}

void test_lines_compare() {
    const StatusLines a = describeStatus(running());
    StatusLines b = a;
    TEST_ASSERT_TRUE(a == b);
    b.total = "Total 1";
    TEST_ASSERT_TRUE(a != b);
}

void test_update_lines() {
    const StatusLines r = describeUpdate(UpdatePhase::Receiving, 45, "IP 10.50.0.11");
    TEST_ASSERT_TRUE(r.updating);
    TEST_ASSERT_EQUAL(OutputState::Stopped, r.output);
    TEST_ASSERT_EQUAL_STRING("Actualizando 45 %", r.frequency.c_str());
    TEST_ASSERT_EQUAL_STRING("La salida está parada", r.outputDetail.c_str());
    TEST_ASSERT_EQUAL_STRING("No desenchufes la placa", r.inputDuty.c_str());
    TEST_ASSERT_EQUAL_STRING("IP 10.50.0.11", r.network.c_str());
    TEST_ASSERT_EQUAL_STRING("Actualizando 100 %",
                             describeUpdate(UpdatePhase::Receiving, 250, "").frequency.c_str());

    const StatusLines d = describeUpdate(UpdatePhase::Done, 100, "IP 10.50.0.11");
    TEST_ASSERT_TRUE(d.updating);
    TEST_ASSERT_EQUAL_STRING("Actualizado", d.frequency.c_str());
    TEST_ASSERT_EQUAL_STRING("Reiniciando...", d.outputDetail.c_str());

    const StatusLines f = describeUpdate(UpdatePhase::Failed, 30, "IP 10.50.0.11");
    TEST_ASSERT_FALSE(f.updating);  // red, like a stopped output
    TEST_ASSERT_EQUAL_STRING("Actualización fallida", f.frequency.c_str());
    TEST_ASSERT_EQUAL_STRING("Sigue el firmware de antes", f.outputDetail.c_str());

    StatusLines other = r;
    other.updating = false;
    TEST_ASSERT_TRUE(r != other);  // the colour alone is a change to redraw
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_grouped);
    RUN_TEST(test_frequency_six_digits);
    RUN_TEST(test_frequency_rounding_carries);
    RUN_TEST(test_frequency_nonsense);
    RUN_TEST(test_percent);
    RUN_TEST(test_running_lines);
    RUN_TEST(test_burst_and_stopped);
    RUN_TEST(test_input_without_duty_or_signal);
    RUN_TEST(test_network_lines);
    RUN_TEST(test_lines_compare);
    RUN_TEST(test_update_lines);
    return UNITY_END();
}
