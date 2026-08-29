import { motion } from 'framer-motion';
import { ButtonHTMLAttributes } from 'react';

type GradientButtonProps = Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  'onAnimationStart' | 'onAnimationEnd' | 'onDrag' | 'onDragStart' | 'onDragEnd'
>;

export function GradientButton({ children, className = '', ...props }: GradientButtonProps) {
  return (
    <motion.button
      whileHover={{ scale: 1.02, y: -2 }}
      whileTap={{ scale: 0.98 }}
      className={`px-6 py-3 rounded-full font-semibold text-white bg-gradient-to-r from-purple-500 to-pink-500 hover:shadow-lg disabled:opacity-60 disabled:pointer-events-none ${className}`}
      {...props}
    >
      {children}
    </motion.button>
  );
}
