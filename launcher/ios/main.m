/* The iPhone shell of the picture test: one full-screen Metal view for the Vulkan layer (MoltenVK), and the log as text over it (tap: hide / show).
   The log is also kept as log.txt in the app's folder in Files. */
#import <UIKit/UIKit.h>
#import <QuartzCore/CAMetalLayer.h>
#include <pthread.h>
#include <unistd.h>
#include "plat.h"
#include "plat_posix.h"

int picture(const char* path);
extern volatile int picture_stopped;
static CAMetalLayer* layer;
static int width, height, hertz = 60;
static UILabel* text;

@interface MetalView : UIView
@end
@implementation MetalView
+ (Class)layerClass { return CAMetalLayer.class; }
@end

/* ---- what gpu.c asks of a system (plat.h) */
void* plat_window(int w, int h, int full, const char* title, int gl) { plat_resized(width, height); return (__bridge void*)layer; }
void plat_events(void) {}
void plat_resize(int w, int h, int full) {}
void plat_screen(int* w, int* h) { *w = width, *h = height; }
int plat_refresh_rate(void) { return hertz; }
void plat_present_current(void) {}
void plat_drawing_current(void) {}
void plat_swap(void) {}
void plat_swap_interval(int n) {}
void plat_shot(const char* name, int w, int h, const unsigned char* rgb) {}

/* ---- the log: whatever is printed, on the screen and in log.txt */
static void* show_log(void* p) {
    int from = (int)(intptr_t)p;
    NSString* folder = NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject;
    FILE* file = fopen([folder stringByAppendingPathComponent:@"log.txt"].UTF8String, "w");
    NSMutableArray<NSString*>* lines = [NSMutableArray new];
    FILE* in = fdopen(from, "r");
    char b[1000];
    while (fgets(b, sizeof b, in)) @autoreleasepool {
        if (file) fputs(b, file), fflush(file);
        NSString* s = [[NSString stringWithUTF8String:b] stringByTrimmingCharactersInSet:NSCharacterSet.newlineCharacterSet];
        if (!s) continue;
        [lines addObject:s];
        if (lines.count > 14) [lines removeObjectAtIndex:0];
        NSString* all = [lines componentsJoinedByString:@"\n"];
        dispatch_async(dispatch_get_main_queue(), ^{ text.text = all; });
    }
    return 0;
}
int game_main(int argc, char** argv) {
    NSString* mine = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject stringByAppendingPathComponent:@"picture.bin"];
    NSString* path = [NSFileManager.defaultManager fileExistsAtPath:mine] ? mine : [NSBundle.mainBundle pathForResource:@"picture" ofType:@"bin"];
    int r = picture(path ? path.UTF8String : "picture.bin");
    for (;;) sleep(1000);                        /* the log stays to be read */
    return r;
}

@interface Controller : UIViewController
@end
@implementation Controller
- (void)loadView { self.view = [MetalView new]; }
- (BOOL)prefersStatusBarHidden { return YES; }
- (BOOL)prefersHomeIndicatorAutoHidden { return YES; }
- (UIInterfaceOrientationMask)supportedInterfaceOrientations { return UIInterfaceOrientationMaskLandscape; }
- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = UIColor.blackColor;
    text = [UILabel new];
    text.numberOfLines = 0;
    text.font = [UIFont monospacedSystemFontOfSize:9 weight:UIFontWeightRegular];
    text.textColor = UIColor.whiteColor;
    text.backgroundColor = [UIColor colorWithWhite:0 alpha:0.5];
    text.text = @"starting";
    text.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:text];
    UILayoutGuide* safe = self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[text.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor], [text.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor],
                                              [text.trailingAnchor constraintLessThanOrEqualToAnchor:safe.trailingAnchor]]];
    [self.view addGestureRecognizer:[[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(tapped)]];
}
- (void)tapped { text.hidden = !text.hidden; }
- (void)viewDidLayoutSubviews {
    [super viewDidLayoutSubviews];
    static int started;
    CGSize s = self.view.bounds.size;
    if (started || s.width <= s.height) return;  /* not turned to landscape yet */
    started = 1;
    CGFloat k = UIScreen.mainScreen.nativeScale;
    layer = (CAMetalLayer*)self.view.layer;
    layer.contentsScale = k;
    layer.opaque = YES;
    width = (int)(s.width * k + 0.5), height = (int)(s.height * k + 0.5);
    layer.drawableSize = CGSizeMake(width, height);
    char size[40];
    snprintf(size, sizeof size, "%dx%d", width, height);
    setenv("WINDOW", size, 1);
    setenv("WIDE", "1", 1), setenv("SCALE", "3", 1), setenv("AA", "4", 1), setenv("LOOK", "0", 1), setenv("FPS", "60", 1), setenv("MESHLOG", "1", 1);
    int p[2];
    if (!pipe(p)) {
        pthread_t t;
        dup2(p[1], 1), dup2(p[1], 2);            /* MoltenVK writes its own messages to the second */
        pthread_create(&t, 0, show_log, (void*)(intptr_t)p[0]);
    }
    setvbuf(stdout, 0, _IONBF, 0);
    printf("[app] %s, iOS %s, screen %s\n", UIDevice.currentDevice.model.UTF8String, UIDevice.currentDevice.systemVersion.UTF8String, size);
    static char* argv[] = {"picture", 0};
    start_game(1, argv);
}
@end

@interface App : UIResponder <UIApplicationDelegate>
@property (strong, nonatomic) UIWindow* window;
@end
@implementation App
- (BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)options {
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = [Controller new];
    [self.window makeKeyAndVisible];
    app.idleTimerDisabled = YES;
    return YES;
}
- (void)applicationWillResignActive:(UIApplication*)app { picture_stopped = 1; }      /* iOS ends an app that draws in the background */
- (void)applicationDidBecomeActive:(UIApplication*)app { picture_stopped = 0; }
@end
int main(int argc, char** argv) { @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(App.class)); } }
