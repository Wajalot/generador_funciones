#pragma once

#include <cstddef>
#include <string>

// Builds command lines from a byte stream (the USB port or a TCP client), so
// every transport splits and limits lines the same way. Pure logic: tested on
// the PC.
//
// A line ends at '\n'; a '\r' right before it is dropped ("\r\n" from
// terminals and sockets). Empty lines are ignored. A line longer than the
// limit is dropped whole, up to its '\n', and reported once as TooLong, so a
// runaway sender can neither eat the memory nor have the tail of its line run
// as a command of its own.
class LineAssembler {
public:
    enum class Result { None, Line, TooLong };

    explicit LineAssembler(std::size_t maxLength) : maxLength_(maxLength) {}

    // Feeds one byte. On Line, the line (without the newline) is in line()
    // until the next call.
    Result feed(char c) {
        if (c == '\n') {
            const bool tooLong = overflow_;
            overflow_ = false;
            line_.swap(buffer_);
            buffer_.clear();
            if (!line_.empty() && line_.back() == '\r') line_.pop_back();
            if (tooLong) {
                line_.clear();
                return Result::TooLong;
            }
            return line_.empty() ? Result::None : Result::Line;
        }
        if (overflow_) return Result::None;
        // One extra byte of room for the '\r' of a line exactly at the limit.
        if (buffer_.size() >= maxLength_ + 1 || (buffer_.size() == maxLength_ && c != '\r')) {
            overflow_ = true;
            buffer_.clear();
            return Result::None;
        }
        if (buffer_.empty()) buffer_.reserve(32);
        buffer_ += c;
        return Result::None;
    }

    const std::string& line() const { return line_; }

    // Drops a half-received line (for a client that disconnects).
    void reset() {
        buffer_.clear();
        line_.clear();
        overflow_ = false;
    }

private:
    std::size_t maxLength_;
    std::string buffer_;
    std::string line_;
    bool overflow_ = false;
};
