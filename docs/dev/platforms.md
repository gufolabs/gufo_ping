# Supported Platforms

## Binary Wheels

Following binary wheels are provided with latest release:

| OS                       | Arch    | Libc                  | 3.11                       | 3.12                       | 3.13                       | 3.14                       | 3.15                       |
| ------------------------ | ------- | --------------------- | -------------------------- | -------------------------- | -------------------------- | -------------------------- | -------------------------- |
| :simple-linux: Linux     | x86_64  | Glibc 2.28            | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      |
| :simple-linux: Linux     | aarch64 | Glibc 2.28            | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      |
| :simple-linux: Linux     | x86_64  | Musl 1.2              | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      |
| :simple-linux: Linux     | aarch64 | Musl 1.2              | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      |
| :simple-macos: MacOS     | x86_64  |                       | :material-close-thick:[^1] | :material-close-thick:[^1] | :material-close-thick:[^1] | :material-close-thick:[^1] | :material-close-thick:[^1] |
| :simple-macos: MacOS     | arm64   |                       | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      | :material-check-bold:      |
| :simple-windows: Windows | x86_64  |                       | :material-close-thick:[^2] | :material-close-thick:[^2] | :material-close-thick:[^2] | :material-close-thick:[^2] | :material-close-thick:[^2] |
| :simple-freebsd: FreeBSD | x86_64  |                       | :material-close-thick:[^3] | :material-close-thick:[^3] | :material-close-thick:[^3] | :material-close-thick:[^3] | :material-close-thick:[^3] |

[^1]: Not built. Only ARM64 MacOS wheels are provided.
[^2]: Not supported yet. Needs separate implementation due to different raw sockets API.
[^3]: Volunteers are needed.
