#ifndef UMI_MODULE_HPP
#define UMI_MODULE_HPP

#include <iostream>

namespace umi {
    class Module {
    public:
        Module() = default;
        virtual ~Module() = default;
        
        virtual void initialize() = 0;
        virtual void process() = 0;
        virtual void shutdown() = 0;
    };
}

#endif // UMI_MODULE_HPP
