export const getCurrencySymbol = (currencyCode: string): string => {
  switch (currencyCode) {
    case "INR":
      return "?";
    case "USD":
      return "$";
    default:
      return currencyCode;
  }
};
