// piowm_load: load the PIO watermark (32 kHz comb + PPS) onto two GPIO pins of a Raspberry Pi 5.
//
// UNTESTED (Hardy, 2026-12-12): never compiled against piolib and never run. The programs it loads are proven in
// simulation only (piowm.py --selftest). Expect to fix API names on first build; piolib follows the pico-sdk's.
// Build (on the Pi 5; needs Raspberry Pi's piolib headers and library):
//     python3 piowm.py --emit-header && gcc -O2 -o piowm_load piowm_load.c -lpio
// Run:   piowm_load --help
//        piowm_load --arm --comb-pin 17 --pps-pin 27                      free-running
//        piowm_load --arm --comb-pin 17 --pps-pin 27 --slip lengthen --m 8   slip every 8th period (about -20 ppm)
// While it runs, a line on stdin "m <M>" changes the slip interval at the next slip. Ctrl-C stops both state
// machines and returns the pins to inputs. THE FIRST PPS AFTER START IS A TRANSIENT: discard it.
// It drives two GPIO pins at 3.3 V: check nothing else is wired to them. It refuses to act without --arm.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include "piolib.h"
#include "piowm_programs.h"

static volatile int stop;
static void on_sig(int s) { (void)s; stop = 1; }

static void usage(void) {
    puts("piowm_load --arm --comb-pin N --pps-pin N [--slip free|lengthen|shorten] [--m M] [--pps-high-periods H]\n"
         "  Loads a 32,000 Hz comb and a 1 Hz PPS (counted from the comb) onto two Pi 5 GPIO pins via the RP1 PIO.\n"
         "  --slip lengthen: every M-th comb period is 5 ns longer (comb slower); shorten: 5 ns shorter.\n"
         "  Rate offset = 1/(6250*M): M=8 is 20 ppm. Default free-running. H default 3200 (100 ms).\n"
         "  Without --arm nothing is touched. UNTESTED on hardware.\n"
         "  It does NOT check the pins are free: run 'pinctrl get <comb>,<pps>' first; both must be inputs.\n"
         "  It does NOT log the slip schedule: add that before any steered capture (README).");
}

int main(int argc, char **argv) {
    int arm = 0, comb_pin = -1, pps_pin = -1, H = 3200; unsigned M = 1000; const char *slip = "free";
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--help") || !strcmp(argv[i], "-h")) { usage(); return 0; }
        else if (!strcmp(argv[i], "--arm")) arm = 1;
        else if (!strcmp(argv[i], "--comb-pin") && i + 1 < argc) comb_pin = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--pps-pin") && i + 1 < argc) pps_pin = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--slip") && i + 1 < argc) slip = argv[++i];
        else if (!strcmp(argv[i], "--m") && i + 1 < argc) M = strtoul(argv[++i], 0, 10);
        else if (!strcmp(argv[i], "--pps-high-periods") && i + 1 < argc) H = atoi(argv[++i]);
        else { usage(); return 2; }
    }
    const uint16_t *comb; unsigned N;
    if (!strcmp(slip, "free")) { comb = piowm_comb_free; N = PIOWM_COMB_FREE_N; }
    else if (!strcmp(slip, "lengthen")) { comb = piowm_comb_lengthen; N = PIOWM_COMB_LENGTHEN_N; }
    else if (!strcmp(slip, "shorten")) { comb = piowm_comb_shorten; N = PIOWM_COMB_SHORTEN_N; }
    else { usage(); return 2; }
    if (!arm || comb_pin < 0 || pps_pin < 0 || comb_pin == pps_pin || M < 1 || H < 1 || H >= PIOWM_PERIODS_PER_SECOND) {
        usage(); return 2;
    }

    PIO pio = pio0;
    int sm_comb = pio_claim_unused_sm(pio, true), sm_pps = pio_claim_unused_sm(pio, true);
    struct pio_program pc = { .instructions = comb, .length = PIOWM_COMB_LEN, .origin = -1 };
    struct pio_program pp = { .instructions = piowm_pps, .length = PIOWM_PPS_LEN, .origin = -1 };
    uint oc = pio_add_program(pio, &pc), op = pio_add_program(pio, &pp);

    pio_sm_config c = pio_get_default_sm_config();
    sm_config_set_wrap(&c, oc + PIOWM_COMB_WRAP_TARGET, oc + PIOWM_COMB_WRAP);
    sm_config_set_sideset(&c, 1, false, false);
    sm_config_set_sideset_pins(&c, comb_pin);
    sm_config_set_clkdiv(&c, 1.0f);                      // 200 MHz: the timing assumes exactly this
    pio_gpio_init(pio, comb_pin);
    pio_sm_set_consecutive_pindirs(pio, sm_comb, comb_pin, 1, true);
    pio_sm_init(pio, sm_comb, oc, &c);

    pio_sm_config p = pio_get_default_sm_config();
    sm_config_set_wrap(&p, op + PIOWM_PPS_WRAP_TARGET, op + PIOWM_PPS_WRAP);
    sm_config_set_sideset(&p, 1, false, false);
    sm_config_set_sideset_pins(&p, pps_pin);
    sm_config_set_in_pins(&p, comb_pin);                 // the PPS machine counts the comb pin
    sm_config_set_clkdiv(&p, 1.0f);
    pio_gpio_init(pio, pps_pin);
    pio_sm_set_consecutive_pindirs(pio, sm_pps, pps_pin, 1, true);
    pio_sm_init(pio, sm_pps, op, &p);

    pio_sm_put_blocking(pio, sm_comb, N);                // order matters: N, then M-1
    pio_sm_put_blocking(pio, sm_comb, M - 1);
    pio_sm_put_blocking(pio, sm_pps, PIOWM_PERIODS_PER_SECOND - H - 1);   // low periods - 1, then high - 1
    pio_sm_put_blocking(pio, sm_pps, H - 1);
    pio_sm_set_enabled(pio, sm_pps, true);               // PPS machine first: it waits on the comb
    pio_sm_set_enabled(pio, sm_comb, true);
    fprintf(stderr, "piowm: comb on GPIO%d (%s, N=%u, M=%u), PPS on GPIO%d (high %d periods). "
            "Discard the first PPS. Ctrl-C to stop.\n", comb_pin, slip, N, M, pps_pin, H);

    signal(SIGINT, on_sig); signal(SIGTERM, on_sig);
    char line[64];
    while (!stop && fgets(line, sizeof line, stdin)) {   // "m <M>": new slip interval at the next slip
        unsigned m;
        if (sscanf(line, "m %u", &m) == 1 && m >= 1) {
            pio_sm_put_blocking(pio, sm_comb, m - 1);
            fprintf(stderr, "piowm: M=%u queued\n", m);
        }
    }
    while (!stop) pause();
    pio_sm_set_enabled(pio, sm_comb, false);
    pio_sm_set_enabled(pio, sm_pps, false);
    pio_sm_set_consecutive_pindirs(pio, sm_comb, comb_pin, 1, false);
    pio_sm_set_consecutive_pindirs(pio, sm_pps, pps_pin, 1, false);
    fprintf(stderr, "piowm: stopped, pins released to inputs\n");
    return 0;
}
