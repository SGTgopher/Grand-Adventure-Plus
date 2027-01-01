/* What the program and a mod tell each other.  Change MOD_API whenever anything here changes. */
#include <stdint.h>
#define MOD_API 3
typedef struct {                             /* the registers: the first part of CPU in ppc.h */
    uint32_t r[32];
    double f[32], ps1[32];
    uint32_t cr, lr, ctr, ca, so, msr;
} GaCpu;
typedef struct ModHook {
    uint32_t at;                             /* the game function */
    const char* name;
    void (*enter)(GaCpu*);
    struct ModHook* next;                    /* of the same mod */
    struct ModHook* under;                   /* set by the program: what it lies around, 0 = the game's own code */
    int number;                              /* set by the program */
    void* owner;
} ModHook;
typedef struct { uint32_t at; void (*code)(GaCpu*); } ModCode;       /* a function at an address of its own; where the game has one there, it takes its place below all hooks */
typedef struct {
    ModHook* hooks;
    void (*step)(void);
    const ModCode* code; int codes;          /* sorted by address.  A mod with these cannot be exchanged while playing */
    void (*load)(void);                      /* once, before the game starts: changes to the game's memory */
    void (*off)(void);                       /* the player switched the mod off while playing: put back what it changed */
    uint32_t keep_size; void** kept;         /* memory that stays when the mod is exchanged or switched off and on; zero at first */
} ModInfo;
typedef struct {
    int version;
    uint32_t cpu_size, registers_size;
    GaCpu* cpu;
    uint8_t* ram;
    void (*call)(uint32_t at);
    void (*under)(ModHook*);
    unsigned long (*frame)(void);
    int (*print)(const char*, ...);
} ModApi;
