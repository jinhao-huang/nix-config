#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/param.h>
#include <sys/stat.h>
#include <unistd.h>

#define EX_ERROR 1
#define EX_MISSING 2
#define EX_INVALID_PATH 3
#define EX_USAGE 64
#define EX_MDS_UNAVAILABLE 75
#define EX_API_UNAVAILABLE 78

#define METADATA_FRAMEWORK_PATH \
  "/System/Library/Frameworks/CoreServices.framework/Frameworks/Metadata.framework/Metadata"

typedef CFArrayRef (*md_copy_exclusion_list_fn)(void);
typedef int32_t (*md_set_exclusion_fn)(CFStringRef, int);

static int write_nul_string(const char *s) {
  size_t len = strlen(s);
  if (fwrite(s, 1, len + 1, stdout) != len + 1) {
    fprintf(stderr, "failed to write output\n");
    return EX_ERROR;
  }
  return 0;
}

static int probe_mds_available(void *fw) {
  void *sym = dlsym(fw, "_MDCopyExclusionList");
  if (!sym) {
    return 0;
  }
  md_copy_exclusion_list_fn copy_list = NULL;
  memcpy(&copy_list, &sym, sizeof(copy_list));
  CFArrayRef arr = copy_list();
  if (!arr) {
    return 0;
  }
  CFRelease(arr);
  return 1;
}

static char *strip_trailing_slashes(const char *path) {
  size_t len = strlen(path);
  while (len > 1 && path[len - 1] == '/') {
    len--;
  }
  char *copy = malloc(len + 1);
  if (!copy) {
    return NULL;
  }
  memcpy(copy, path, len);
  copy[len] = '\0';
  return copy;
}

static int cmd_canon(const char *raw_path) {
  if (raw_path[0] != '/') {
    fprintf(stderr, "path must be absolute: %s\n", raw_path);
    return EX_INVALID_PATH;
  }

  char *path = strip_trailing_slashes(raw_path);
  if (!path) {
    fprintf(stderr, "out of memory\n");
    return EX_ERROR;
  }

  int fd = open(path, O_EVTONLY | O_NONBLOCK | O_NOFOLLOW);
  int open_errno = errno;
  free(path);

  if (fd < 0) {
    if (open_errno == ENOENT) {
      return EX_MISSING;
    }
    if (open_errno == ELOOP) {
      fprintf(stderr, "symlink path not allowed: %s\n", raw_path);
      return EX_INVALID_PATH;
    }
    if (open_errno == ENOTDIR) {
      fprintf(stderr, "path ancestor is not a directory: %s\n", raw_path);
      return EX_INVALID_PATH;
    }
    fprintf(stderr, "open(%s) failed: %s\n", raw_path, strerror(open_errno));
    return EX_ERROR;
  }

  struct stat st;
  if (fstat(fd, &st) != 0) {
    int saved = errno;
    close(fd);
    fprintf(stderr, "fstat(%s) failed: %s\n", raw_path, strerror(saved));
    return EX_ERROR;
  }
  if (!S_ISDIR(st.st_mode)) {
    close(fd);
    fprintf(stderr, "path is not a directory: %s\n", raw_path);
    return EX_INVALID_PATH;
  }

  char buf[MAXPATHLEN];
  if (fcntl(fd, F_GETPATH, buf) < 0) {
    int saved = errno;
    close(fd);
    fprintf(stderr, "fcntl(F_GETPATH, %s) failed: %s\n", raw_path, strerror(saved));
    return EX_ERROR;
  }
  close(fd);

  if (write_nul_string(buf) != 0 || fflush(stdout) != 0) {
    return EX_ERROR;
  }
  return 0;
}

static int cmd_list(void *fw) {
  void *sym = dlsym(fw, "_MDCopyExclusionList");
  if (!sym) {
    fprintf(stderr, "symbol _MDCopyExclusionList not found\n");
    return EX_API_UNAVAILABLE;
  }

  md_copy_exclusion_list_fn copy_list = NULL;
  memcpy(&copy_list, &sym, sizeof(copy_list));

  CFArrayRef arr = copy_list();
  if (!arr) {
    fprintf(stderr, "_MDCopyExclusionList returned NULL\n");
    return EX_MDS_UNAVAILABLE;
  }
  if (CFGetTypeID(arr) != CFArrayGetTypeID()) {
    CFRelease(arr);
    fprintf(stderr, "_MDCopyExclusionList returned unexpected type\n");
    return EX_API_UNAVAILABLE;
  }

  CFIndex count = CFArrayGetCount(arr);
  for (CFIndex i = 0; i < count; i++) {
    CFTypeRef item = CFArrayGetValueAtIndex(arr, i);
    if (!item || CFGetTypeID(item) != CFStringGetTypeID()) {
      continue;
    }
    CFStringRef str = (CFStringRef)item;
    CFIndex max_utf8 =
        CFStringGetMaximumSizeForEncoding(CFStringGetLength(str), kCFStringEncodingUTF8);
    if (max_utf8 < 0) {
      fprintf(stderr, "skipping exclusion path: invalid CFString length\n");
      continue;
    }
    CFIndex buf_size = max_utf8 + 1;
    char *buf = malloc((size_t)buf_size);
    if (!buf) {
      CFRelease(arr);
      fprintf(stderr, "out of memory\n");
      return EX_ERROR;
    }
    if (CFStringGetCString(str, buf, buf_size, kCFStringEncodingUTF8)) {
      if (write_nul_string(buf) != 0) {
        free(buf);
        CFRelease(arr);
        return EX_ERROR;
      }
    } else {
      fprintf(stderr, "skipping exclusion path: UTF-8 conversion failed\n");
    }
    free(buf);
  }

  CFRelease(arr);
  if (fflush(stdout) != 0) {
    return EX_ERROR;
  }
  return 0;
}

static int cmd_set(void *fw, const char *path, int exclude) {
  if (path[0] != '/') {
    fprintf(stderr, "path must be absolute: %s\n", path);
    return EX_INVALID_PATH;
  }
  if (strlen(path) >= PATH_MAX) {
    fprintf(stderr, "path exceeds PATH_MAX: %s\n", path);
    return EX_INVALID_PATH;
  }

  char *trimmed = strip_trailing_slashes(path);
  if (!trimmed) {
    fprintf(stderr, "out of memory\n");
    return EX_ERROR;
  }
  struct stat st;
  if (lstat(trimmed, &st) == 0) {
    if (S_ISLNK(st.st_mode)) {
      free(trimmed);
      fprintf(stderr, "symlink path not allowed: %s\n", path);
      return EX_INVALID_PATH;
    }
    if (exclude && !S_ISDIR(st.st_mode)) {
      free(trimmed);
      fprintf(stderr, "path is not a directory: %s\n", path);
      return EX_INVALID_PATH;
    }
  }
  free(trimmed);

  void *sym = dlsym(fw, "_MDSetExclusion");
  if (!sym) {
    fprintf(stderr, "symbol _MDSetExclusion not found\n");
    return EX_API_UNAVAILABLE;
  }

  md_set_exclusion_fn set_exclusion = NULL;
  memcpy(&set_exclusion, &sym, sizeof(set_exclusion));

  CFStringRef str = CFStringCreateWithCString(kCFAllocatorDefault, path, kCFStringEncodingUTF8);
  if (!str) {
    fprintf(stderr, "failed to encode path as CFString: %s\n", path);
    return EX_ERROR;
  }

  int32_t rc = set_exclusion(str, exclude);
  CFRelease(str);

  if (rc == 0) {
    return 0;
  }
  if (rc == -1) {
    if (!probe_mds_available(fw)) {
      fprintf(stderr, "_MDSetExclusion(%s, %d) failed: mds unavailable (-1)\n", path, exclude);
      return EX_MDS_UNAVAILABLE;
    }
    fprintf(stderr, "_MDSetExclusion(%s, %d) returned -1\n", path, exclude);
    return EX_ERROR;
  }

  fprintf(stderr, "_MDSetExclusion(%s, %d) returned %d\n", path, exclude, (int)rc);
  return EX_ERROR;
}

int main(int argc, char **argv) {
  if (argc < 2) {
    fprintf(stderr, "usage: %s <list|canon|add|remove> [path]\n", argv[0]);
    return EX_USAGE;
  }

  if (strcmp(argv[1], "canon") == 0) {
    if (argc != 3) {
      fprintf(stderr, "usage: %s canon <path>\n", argv[0]);
      return EX_USAGE;
    }
    return cmd_canon(argv[2]);
  }

  if (!((strcmp(argv[1], "list") == 0 && argc == 2) ||
        (strcmp(argv[1], "add") == 0 && argc == 3) ||
        (strcmp(argv[1], "remove") == 0 && argc == 3))) {
    fprintf(stderr, "usage: %s <list|canon|add|remove> [path]\n", argv[0]);
    return EX_USAGE;
  }

  void *fw = dlopen(METADATA_FRAMEWORK_PATH, RTLD_LAZY | RTLD_LOCAL);
  if (!fw) {
    const char *err = dlerror();
    fprintf(stderr, "dlopen(%s) failed: %s\n", METADATA_FRAMEWORK_PATH,
            err ? err : "unknown error");
    return EX_API_UNAVAILABLE;
  }

  int rc = EX_USAGE;
  if (strcmp(argv[1], "list") == 0) {
    rc = cmd_list(fw);
  } else if (strcmp(argv[1], "add") == 0) {
    rc = cmd_set(fw, argv[2], 1);
  } else if (strcmp(argv[1], "remove") == 0) {
    rc = cmd_set(fw, argv[2], 0);
  }

  dlclose(fw);
  return rc;
}
