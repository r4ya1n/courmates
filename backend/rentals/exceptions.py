class RentalRequestError(ValueError):
    pass


class RentalRequestNotFound(RentalRequestError):
    pass


class RentalRequestAlreadyPaused(RentalRequestError):
    pass


class RentalRequestAlreadyActive(RentalRequestError):
    pass


class InvalidPriceRange(RentalRequestError):
    pass


class RentalRequestAlreadyExists(RentalRequestError):
    pass


class ListingError(ValueError):
    pass


class ListingAlreadyExists(ListingError):
    pass


class ListingNotFound(ListingError):
    pass


class ListingAlreadyPaused(ListingError):
    pass


class ListingAlreadyActive(ListingError):
    pass


class InvalidBatteryCount(ListingError):
    pass


class InvalidBatteryCapacity(ListingError):
    pass


class InvalidBikeModel(ListingError):
    pass


class InvalidPhotoIds(ListingError):
    pass


class EquipmentUnavailable(ListingError):
    pass


class StaleListing(ListingError):
    pass


class RentalValidationError(RentalRequestError, ListingError):
    """Validation errors handled by both rental requests and listings."""


class PastDates(RentalValidationError):
    pass


class MissingDates(RentalValidationError):
    pass


class MicrodistrictUnavailable(RentalValidationError):
    pass


class NonPositivePrice(RentalValidationError):
    pass


class InvalidDates(RentalValidationError):
    pass
