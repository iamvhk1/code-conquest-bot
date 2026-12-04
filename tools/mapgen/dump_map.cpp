// dump_map.cpp: print one generated map as JSON, using the engine's own generator.
//   dump_map <players> <seed> <width> <height> [--ascii]
// Builds natively (no POSIX needed): only game.hpp/config.hpp are included.
#include "../../Engine/engine/game.hpp"
#include <cstdlib>
#include <iostream>

int main(int argc, char** argv) {
    if(argc < 5) { std::cerr << "usage: dump_map <players> <seed> <width> <height> [--ascii]\n"; return 2; }
    int P = std::atoi(argv[1]);
    uint64_t seed = std::strtoull(argv[2], nullptr, 10);
    Config cfg;
    cfg.width = std::atoi(argv[3]);
    cfg.height = std::atoi(argv[4]);
    cfg.validate();
    Game g(cfg, P, seed);
    if(argc > 5 && std::string(argv[5]) == "--ascii") { std::cout << g.ascii_map(); return 0; }

    const int N = g.W * g.H;
    std::string s = "{\"players\":" + std::to_string(P) + ",\"seed\":" + std::to_string(seed) +
                    ",\"width\":" + std::to_string(g.W) + ",\"height\":" + std::to_string(g.H) + ",\"vaults\":[";
    for(size_t p = 0; p < g.sites.size(); ++p)
        s += std::string(p ? "," : "") + "[" + std::to_string(g.sites[p].first) + "," + std::to_string(g.sites[p].second) + "]";
    s += "],\"rock\":\"";
    for(int i = 0; i < N; ++i) s += g.rock[i] ? '1' : '0';
    s += "\",\"oil\":[";
    for(int i = 0, f = 1; i < N; ++i) if(g.oil[i]) { s += (f ? "" : ",") + std::to_string(i); f = 0; }
    s += "],\"mines\":[";
    for(int i = 0, f = 1; i < N; ++i) if(g.hazard[i]) { s += (f ? "" : ",") + std::to_string(i); f = 0; }
    s += "],\"portals\":[";
    for(size_t k = 0; k < g.portals.size(); ++k)
        s += std::string(k ? "," : "") + "[" + std::to_string(g.portals[k].first) + "," + std::to_string(g.portals[k].second) + "]";
    s += "],\"ore\":[";
    for(int i = 0; i < N; ++i) s += (i ? "," : "") + std::to_string(g.ore[i]);
    s += "]}";
    std::cout << s << "\n";
    return 0;
}
