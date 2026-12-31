/* never called without a window: stops if it is */
#include <stdio.h>
#include <stdlib.h>
void glBindTexture(void) { puts("STOPPED: glBindTexture called"); exit(3); }
void glBlendFunc(void) { puts("STOPPED: glBlendFunc called"); exit(3); }
void glClear(void) { puts("STOPPED: glClear called"); exit(3); }
void glClearColor(void) { puts("STOPPED: glClearColor called"); exit(3); }
void glClearDepth(void) { puts("STOPPED: glClearDepth called"); exit(3); }
void glColorMask(void) { puts("STOPPED: glColorMask called"); exit(3); }
void glCullFace(void) { puts("STOPPED: glCullFace called"); exit(3); }
void glDeleteTextures(void) { puts("STOPPED: glDeleteTextures called"); exit(3); }
void glDepthFunc(void) { puts("STOPPED: glDepthFunc called"); exit(3); }
void glDepthMask(void) { puts("STOPPED: glDepthMask called"); exit(3); }
void glDisable(void) { puts("STOPPED: glDisable called"); exit(3); }
void glDrawArrays(void) { puts("STOPPED: glDrawArrays called"); exit(3); }
void glDrawElements(void) { puts("STOPPED: glDrawElements called"); exit(3); }
void glEnable(void) { puts("STOPPED: glEnable called"); exit(3); }
void glFinish(void) { puts("STOPPED: glFinish called"); exit(3); }
void glFlush(void) { puts("STOPPED: glFlush called"); exit(3); }
void glFrontFace(void) { puts("STOPPED: glFrontFace called"); exit(3); }
void glGenTextures(void) { puts("STOPPED: glGenTextures called"); exit(3); }
void glGetIntegerv(void) { puts("STOPPED: glGetIntegerv called"); exit(3); }
void glGetString(void) { puts("STOPPED: glGetString called"); exit(3); }
void glGetTexParameteriv(void) { puts("STOPPED: glGetTexParameteriv called"); exit(3); }
void glPixelStorei(void) { puts("STOPPED: glPixelStorei called"); exit(3); }
void glReadPixels(void) { puts("STOPPED: glReadPixels called"); exit(3); }
void glScissor(void) { puts("STOPPED: glScissor called"); exit(3); }
void glTexImage2D(void) { puts("STOPPED: glTexImage2D called"); exit(3); }
void glTexParameteri(void) { puts("STOPPED: glTexParameteri called"); exit(3); }
void glViewport(void) { puts("STOPPED: glViewport called"); exit(3); }
void* glXGetProcAddress(const unsigned char* s) { return 0; }
