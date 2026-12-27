// Provide std::__1::bad_function_call key function, vtable, and typeinfo for iOS 13.x,
// where system libc++.1.dylib does not export these symbols.
#include <exception>

namespace std {
inline namespace __1 {
class bad_function_call : public exception {
public:
    virtual ~bad_function_call() noexcept;
    virtual const char* what() const noexcept;
};

bad_function_call::~bad_function_call() noexcept = default;

const char* bad_function_call::what() const noexcept {
    return "std::bad_function_call";
}
} // namespace __1
} // namespace std
