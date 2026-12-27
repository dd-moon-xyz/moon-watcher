import pygame

from .config import Settings


class Display:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
        self.surface = None

    def show(self, pixels: bytes) -> None:
        surface = pygame.image.frombytes(pixels, self.settings.size, "RGB")
        self.surface = pygame.transform.rotate(surface, self.settings.rotation)
        self.redraw()

    def redraw(self) -> None:
        if self.surface is not None:
            center = self.screen.get_rect().center
            self.screen.blit(self.surface, self.surface.get_rect(center=center))
            pygame.display.flip()

    def quitting(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (
                event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
            ):
                return True

            if event.type == pygame.WINDOWEXPOSED:
                self.redraw()

        return False
