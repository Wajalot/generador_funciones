#pragma once

#include <Arduino.h>

#include <string>

#include "LineAssembler.h"

// TCP server for the text protocol: the same lines as on USB, one reply per
// command, to whoever sent it. Several clients at once (the PC app and the
// phone); one more is told ERR FULL and dropped.
//
// Written on lwIP sockets, not WiFiClient: recv() returning 0 says reliably
// that a client hung up, and a non-blocking send() lets the server drop a
// client that does not read its replies instead of blocking the loop (and
// with it the generator and the counter). Keepalive frees the slots of
// clients that vanished without hanging up (a phone out of range).
class CommandServer {
public:
    using Handler = void (*)(const std::string& line, Print& out);

    static constexpr int kMaxClients = 4;

    CommandServer(uint16_t port, std::size_t maxLineLength, Handler handler);

    // Call from loop(). Starts listening once the radio is on (the TCP/IP
    // stack exists from then on) and keeps listening after that.
    void update(bool radioOn);

    uint16_t port() const { return port_; }
    unsigned clients() const;

private:
    // A connected client, and a Print that replies to it.
    class Client : public Print {
    public:
        size_t write(uint8_t c) override { return write(&c, 1); }
        size_t write(const uint8_t* data, size_t size) override;

        int fd = -1;
        bool broken = false;  // a send failed: closed at the end of the update
        LineAssembler lines{0};
    };

    bool listen();
    void acceptNew();
    void serve(Client& client);
    void close(Client& client);

    uint16_t port_;
    std::size_t maxLineLength_;
    Handler handler_;
    int listenFd_ = -1;
    Client clients_[kMaxClients];
};
