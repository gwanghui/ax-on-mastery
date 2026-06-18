import { PropertyFilterProps } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

export const PropertyFilterI18nStrings = (): PropertyFilterProps.I18nStrings => {
  const { t } = useTranslation();
  return {
    filteringAriaLabel: "your choice",
    dismissAriaLabel: "Dismiss",

    groupValuesText: "Values",
    groupPropertiesText: "Properties",
    operatorsText: "Operators",

    operationAndText: "and",
    operationOrText: "or",

    operatorLessText: "Less than",
    operatorLessOrEqualText: "Less than or equal",
    operatorGreaterText: "Greater than",
    operatorGreaterOrEqualText: "Greater than or equal",
    operatorContainsText: "Contains",
    operatorDoesNotContainText: "Does not contain",
    operatorEqualsText: "Equals",
    operatorDoesNotEqualText: "Does not equal",

    editTokenHeader: "Edit filter",
    propertyText: "Property",
    operatorText: "Operator",
    valueText: "Value",
    cancelActionText: "Cancel",
    applyActionText: "Apply",
    allPropertiesLabel: "All properties",

    tokenLimitShowMore: "Show more",
    tokenLimitShowFewer: "Show fewer",
    clearFiltersText: "Clear filters",
    removeTokenButtonAriaLabel: (token) =>
      `${t('filter-props.removeTokenButtonAriaLabelPrefix')} ${token.propertyKey} ${token.operator} ${token.value}`,
    enteredTextLabel: (text) => `${t('filter-props.enteredTextLabelPrefix')} "${text}"`,
  };
}
