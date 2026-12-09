#include "CommandServer.h"

#include <cerrno>

#include <lwip/sockets.h>

namespace {

constexpr int kReadChunk = 128;
constexpr int kChunksPerUpdate = 4;  // a flooding client cannot hold the loop for long
constexpr int kKeepIdleS = 30;       // keepalive: first probe after 30 s of silence,
constexpr int kKeepIntervalS = 5;    // then every 5 s,
constexpr int kKeepCount = 3;        // and the client is gone after 3 unanswered: ~45 s

void setNonBlocking(int fd) {
    const int flags = fcntl(fd, F_GETFL, 0);
    fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}

void setIntOption(int fd, int level, int option, int value) {
    setsockopt(fd, level, option, &value, sizeof(value));
}

} // namespace

size_t CommandServer::Client::write(const uint8_t* data, size_t size) {
    if (fd < 0 || broken) return 0;
    // Non-blocking: replies are short and the send buffer holds several
    // kilobytes, so a full buffer means the client stopped reading.
    const int sent = send(fd, data, size, MSG_DONTWAIT);
    if (sent != static_cast<int>(size)) {
        broken = true;
        return sent > 0 ? static_cast<size_t>(sent) : 0;
    }
    return size;
}

CommandServer::CommandServer(uint16_t port, std::size_t maxLineLength, Handler handler)
    : port_(port), maxLineLength_(maxLineLength), handler_(handler) {}

void CommandServer::update(bool radioOn) {
    if (listenFd_ < 0) {
        if (!radioOn || !listen()) return;
    }
    acceptNew();
    for (Client& client : clients_) {
        if (client.fd >= 0) serve(client);
    }
}

unsigned CommandServer::clients() const {
    unsigned n = 0;
    for (const Client& client : clients_) {
        if (client.fd >= 0) ++n;
    }
    return n;
}

bool CommandServer::listen() {
    const int fd = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (fd < 0) return false;
    setIntOption(fd, SOL_SOCKET, SO_REUSEADDR, 1);
    sockaddr_in addr = {};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(port_);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);  // the lab network and the fallback alike
    if (bind(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0 || ::listen(fd, 2) != 0) {
        ::close(fd);
        return false;
    }
    setNonBlocking(fd);
    listenFd_ = fd;
    return true;
}

void CommandServer::acceptNew() {
    for (;;) {
        const int fd = accept(listenFd_, nullptr, nullptr);
        if (fd < 0) return;  // EWOULDBLOCK: nobody waiting
        setNonBlocking(fd);
        setIntOption(fd, IPPROTO_TCP, TCP_NODELAY, 1);  // replies go out at once
        setIntOption(fd, SOL_SOCKET, SO_KEEPALIVE, 1);
        setIntOption(fd, IPPROTO_TCP, TCP_KEEPIDLE, kKeepIdleS);
        setIntOption(fd, IPPROTO_TCP, TCP_KEEPINTVL, kKeepIntervalS);
        setIntOption(fd, IPPROTO_TCP, TCP_KEEPCNT, kKeepCount);

        Client* slot = nullptr;
        for (Client& client : clients_) {
            if (client.fd < 0) {
                slot = &client;
                break;
            }
        }
        if (slot == nullptr) {
            static const char kFull[] = "ERR FULL\n";
            send(fd, kFull, sizeof(kFull) - 1, MSG_DONTWAIT);
            ::close(fd);
            continue;
        }
        slot->fd = fd;
        slot->broken = false;
        slot->lines = LineAssembler(maxLineLength_);
    }
}

void CommandServer::serve(Client& client) {
    char buffer[kReadChunk];
    for (int chunk = 0; chunk < kChunksPerUpdate && !client.broken; ++chunk) {
        const int n = recv(client.fd, buffer, sizeof(buffer), MSG_DONTWAIT);
        if (n == 0) {  // the client hung up
            close(client);
            return;
        }
        if (n < 0) {
            if (errno != EWOULDBLOCK && errno != EAGAIN) close(client);  // reset, or keepalive gave up
            return;
        }
        for (int i = 0; i < n && !client.broken; ++i) {
            switch (client.lines.feed(buffer[i])) {
                case LineAssembler::Result::Line:
                    handler_(client.lines.line(), client);
                    break;
                case LineAssembler::Result::TooLong:
                    client.print("ERR TOOLONG\n");
                    break;
                case LineAssembler::Result::None:
                    break;
            }
        }
        if (n < kReadChunk) break;  // nothing more waiting
    }
    if (client.broken) close(client);
}

void CommandServer::close(Client& client) {
    if (client.fd >= 0) ::close(client.fd);
    client.fd = -1;
    client.broken = false;
    client.lines.reset();
}
